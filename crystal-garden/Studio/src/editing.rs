use super::*;
use std::io::Write;
use std::sync::mpsc::{sync_channel, SyncSender};

struct Session {
    child: std::process::Child,
    output: BufReader<std::process::ChildStdout>,
}
impl Session {
    fn start(root: &std::path::Path, script: &str) -> std::io::Result<Self> {
        let mut child = Command::new(
            cpu(),
        )
        .args(["-IB", "-X", "utf8", "-u"])
        .arg(root.join(script))
        .current_dir(root)
        .creation_flags(NO_WINDOW)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .spawn()?;
        let output = BufReader::new(child.stdout.take().unwrap());
        Ok(Self { child, output })
    }
    fn call(&mut self, q: &Value) -> std::io::Result<String> {
        writeln!(self.child.stdin.as_mut().unwrap(), "{}", q)?;
        let mut line = String::new();
        self.output.read_line(&mut line)?;
        let response: Value = serde_json::from_str(&line)?;
        if response["id"] != q["id"] {
            return Err(std::io::Error::other("Mask response mismatch"));
        }
        Ok(line)
    }
}
impl Drop for Session {
    fn drop(&mut self) {
        drop(self.child.stdin.take());
        let _ = self.child.wait();
    }
}
pub(super) fn channel(
    root: PathBuf,
    proxy: EventLoopProxy<UiEvent>,
    script: &'static str,
) -> SyncSender<Value> {
    let (tx, rx) = sync_channel::<Value>(4);
    thread::spawn(move || {
        let mut session = None;
        for q in rx {
            let result = (|| {
                if session.is_none() {
                    session = Some(Session::start(&root, script)?);
                }
                session.as_mut().unwrap().call(&q)
            })();
            if script == "enhancement_assets.py" && q["op"] == "claim" {
                match result.and_then(|line| Ok(serde_json::from_str::<Value>(&line)?)) {
                    Ok(v) if v["file"].is_string() => {
                        let mut job = q["job"].clone();
                        job["input_image"] = v["file"].clone();
                        task(root.clone(), proxy.clone(), Some(job));
                    }
                    bad => {
                        let reason = bad
                            .ok()
                            .map(|v| v["error"].clone())
                            .unwrap_or(json!("Staging failed"));
                        send(&proxy, json!({"event":"studio_error","error":reason}));
                        let _ = proxy.send_event(UiEvent::Done(1));
                    }
                }
                continue;
            }
            match result {
                Ok(line) => {
                    let _ = proxy.send_event(UiEvent::Data(line));
                }
                Err(e) => {
                    session = None;
                    send(
                        &proxy,
                        json!({"event":if script=="editing_session.py"{"mask_error"}else{"enhancement_asset"},"id":q["id"],"error":format!("Session unavailable. Reopen image. {}",e)}),
                    );
                }
            }
            if q["op"] == "shutdown" {
                session = None;
            }
        }
    });
    tx
}
