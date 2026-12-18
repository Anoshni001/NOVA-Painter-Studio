use super::*;
use std::io::Write;
use std::sync::mpsc::{sync_channel, SyncSender};

struct Session {
    child: std::process::Child,
    output: BufReader<std::process::ChildStdout>,
}
impl Session {
    fn start(root: &std::path::Path) -> std::io::Result<Self> {
        let mut child = Command::new(
            root.parent()
                .unwrap()
                .join(".venv-face-cpu/Scripts/python.exe"),
        )
        .args(["-IB", "-X", "utf8", "-u"])
        .arg(root.join("editing_session.py"))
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
pub(super) fn channel(root: PathBuf, proxy: EventLoopProxy<UiEvent>) -> SyncSender<Value> {
    let (tx, rx) = sync_channel::<Value>(4);
    thread::spawn(move || {
        let mut session = None;
        for q in rx {
            let result = (|| {
                if session.is_none() {
                    session = Some(Session::start(&root)?);
                }
                session.as_mut().unwrap().call(&q)
            })();
            match result {
                Ok(line) => {
                    let _ = proxy.send_event(UiEvent::Data(line));
                }
                Err(e) => {
                    session = None;
                    send(
                        &proxy,
                        json!({"event":"mask_error","id":q["id"],"error":format!("Mask worker unavailable. Reopen image. {}",e)}),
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
