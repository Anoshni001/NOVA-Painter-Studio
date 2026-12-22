#![windows_subsystem = "windows"]
mod editing;
use serde_json::{json, Value};
use std::os::windows::process::CommandExt;
use std::{
    fs,
    io::{BufRead, BufReader},
    path::PathBuf,
    process::{Command, Stdio},
    thread,
    time::{SystemTime, UNIX_EPOCH},
};
use tao::platform::windows::IconExtWindows;
use tao::{
    event::{Event, WindowEvent},
    event_loop::{ControlFlow, EventLoopBuilder, EventLoopProxy},
    window::WindowBuilder,
};
use wry::WebViewBuilder;

#[derive(Debug)]
enum UiEvent {
    Ipc(String),
    Data(String),
    Done(i32),
}
const NO_WINDOW: u32 = 0x08000000;
fn send(proxy: &EventLoopProxy<UiEvent>, v: Value) {
    let _ = proxy.send_event(UiEvent::Data(v.to_string()));
}
fn task(root: PathBuf, proxy: EventLoopProxy<UiEvent>, job: Option<Value>) {
    thread::spawn(move || {
        let run = || -> Result<i32, Box<dyn std::error::Error>> {
            let py = cpu();
            let mut cmd = Command::new(py);
            cmd.args(["-I", "-B", "-X", "utf8", "-u"])
                .arg(root.join("studio_bridge.py"));
            if let Some(job) = job {
                let stamp = SystemTime::now().duration_since(UNIX_EPOCH)?.as_nanos();
                let folder =
                    root.join("studio-requests")
                        .join(format!("{}-{}", std::process::id(), stamp));
                fs::create_dir_all(&folder)?;
                let path = folder.join("input.json");
                fs::write(&path, serde_json::to_vec(&job)?)?;
                send(&proxy, json!({"event":"request_folder","folder":folder}));
                cmd.arg("run").arg(path);
            } else {
                cmd.arg("capabilities");
            }
            let mut child = cmd
                .current_dir(&root)
                .creation_flags(NO_WINDOW)
                .stdout(Stdio::piped())
                .stderr(Stdio::inherit())
                .spawn()?;
            if let Some(out) = child.stdout.take() {
                for line in BufReader::new(out).lines() {
                    match line {
                        Ok(s) => {
                            if serde_json::from_str::<Value>(&s).is_ok() {
                                let _ = proxy.send_event(UiEvent::Data(s));
                            } else {
                                send(&proxy, json!({"event":"worker_log","message":s}));
                            }
                        }
                        Err(e) => {
                            send(
                                &proxy,
                                json!({"event":"studio_error","error":e.to_string()}),
                            );
                            break;
                        }
                    }
                }
            }
            Ok(child.wait()?.code().unwrap_or(1))
        };
        let code = match run() {
            Ok(c) => c,
            Err(e) => {
                send(
                    &proxy,
                    json!({"event":"studio_error","error":e.to_string()}),
                );
                1
            }
        };
        let _ = proxy.send_event(UiEvent::Done(code));
    });
}
fn studio_root()->PathBuf {
    if let Some(arg)=std::env::args_os().nth(1) {
        let p=PathBuf::from(arg);
        if p.join("studio_bridge.py").is_file(){return p}
    }
    let exe=std::env::current_exe().expect("Studio path");
    let dir=exe.parent().expect("Studio directory");
    if dir.join("studio_bridge.py").is_file(){return dir.to_owned()}
    dir.ancestors().nth(2).expect("Missing Studio root").to_owned()
}
fn cpu()->PathBuf {
    if let Some(v)=std::env::var_os("NOVA_CPU"){let p=PathBuf::from(v);if p.is_absolute() && p.is_file(){return p}}
    let root=studio_root();
    let v:Value=fs::read(root.join("../Face/LOCAL_PATHS.json")).ok().and_then(|d|serde_json::from_slice(&d).ok()).unwrap_or(Value::Null);
    let p=PathBuf::from(v["face"].as_str().unwrap_or("")).join("Scripts/python.exe");
    if p.is_absolute() && p.is_file(){p}else{PathBuf::from(r"Z:\NOVA-runtime-unavailable\python.exe")}
}
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let root=studio_root().canonicalize()?;
    // Mirror F05 local launcher defaults on direct launch, before creating threads.
    if std::env::var_os("WEBVIEW2_USER_DATA_FOLDER").is_none(){
        std::env::set_var("WEBVIEW2_USER_DATA_FOLDER",root.join("Profile"));
    }
    if std::env::var_os("NOVA_BONSAI_CACHE").is_none(){
        let cache=PathBuf::from(r"C:\NOVA\WORKSPACE\NOVA-Painter-Lab\source\Bonsai-Image-Demo-main\outputs");
        if cache.join(".triton_cache").is_dir(){std::env::set_var("NOVA_BONSAI_CACHE",cache);}
    }
    let event_loop = EventLoopBuilder::<UiEvent>::with_user_event().build();
    let mut size = tao::dpi::LogicalSize::new(1330.0_f64, 840.0_f64);
    if let Some(m) = event_loop.primary_monitor() {
        let screen = m.size().to_logical::<f64>(m.scale_factor());
        size.width = size.width.min(screen.width - 36.0);
        size.height = size.height.min(screen.height - 110.0);
    }
    let window = WindowBuilder::new()
        .with_window_icon(
            tao::window::Icon::from_path(root.join("NOVA-Painter-Studio.ico"), None).ok(),
        )
        .with_title("NOVA Painter Studio | V0.2 · Emerald Studio")
        .with_inner_size(size)
        .with_min_inner_size(tao::dpi::LogicalSize::new(860.0, 560.0))
        .build(&event_loop)?;
    let proxy = event_loop.create_proxy();
    let ipc = proxy.clone();
    let masks = editing::channel(root.clone(),proxy.clone(),"editing_session.py");
    let assets=editing::channel(root.clone(),proxy.clone(),"enhancement_assets.py");
    let mut enhancing=false;
    let mut accepted=false;
    let webview = WebViewBuilder::new()
        .with_html(
            include_str!("index.html")
                .replace(
                    "</style>",
                    concat!(
                        include_str!("transform.css"),
                        include_str!("gallery.css"),
                        include_str!("experience.css"),include_str!("editing.css"),include_str!("enhancement.css"),include_str!("unified.css"),include_str!("modern.css"),include_str!("garden.css"),
                        "</style>"
                    ),
                )
                .replace(
                    "</nav>",
                    concat!(
                        "</nav>",
                        include_str!("transform.html"),
                        include_str!("gallery.html"),include_str!("editing.html"),include_str!("enhancement.html"),include_str!("unified.html")
                    ),
                )
                .replace("/*APP*/", include_str!("app.js"))
                .replace(
                    "/*GALLERY*/",
                    concat!(
                        include_str!("gallery.js"),
                        "\n",
                        include_str!("transform.js")
                    ),
                )
                .replace("/*EXPERIENCE*/", concat!(include_str!("experience.js"),"\n",include_str!("editing.js"),"\n",include_str!("enhancement.js"),"\n",include_str!("unified.js"),"\n",include_str!("viewer.js"),"\n",include_str!("workflow.js"),"\n",include_str!("management.js"),"\n",include_str!("garden.js"))),
        )
        .with_ipc_handler(move |req| {
            let _ = ipc.send_event(UiEvent::Ipc(req.body().to_owned()));
        })
        .build(&window)?;
    let mut busy = false;
    let mut active_request: Option<PathBuf> = None;
    let mut last_folder: Option<PathBuf> = None;
    let deliver = move |s: &str| {
        if let Ok(encoded) = serde_json::to_string(s) {
            let _ = webview.evaluate_script(&format!("window.receive(JSON.parse({encoded}));"));
        }
    };
    event_loop.run(move |event,_,flow| {
        // Keep native window alive for the lifetime of the WebView.
        let _keep=&window;
        *flow=ControlFlow::Wait;
        match event {
            Event::WindowEvent{event:WindowEvent::CloseRequested,..} => {if busy {deliver(&json!({"event":"notice","message":"Job masih aktif. Tutup setelah selesai."}).to_string());} else {*flow=ControlFlow::Exit;}},
            Event::UserEvent(UiEvent::Ipc(s)) => {
                if s.len()>44*1024*1024 {deliver(&json!({"event":"notice","message":"Request terlalu besar."}).to_string());return;}
                if let Ok(v)=serde_json::from_str::<Value>(&s) {
                    match v.get("action").and_then(Value::as_str) {
                        Some("enhancement_asset")=>{
                            let q=&v["request"];
                            if busy || !matches!(q["op"].as_str(),Some("stage"|"clear"|"native"|"gallery")) || assets.try_send(q.clone()).is_err(){
                                deliver(&json!({"event":"enhancement_asset","id":q["id"],"error":"Invalid request or Studio busy"}).to_string());
                            }
                        },
                        Some("enhance_run") if !busy=>{
                            let job=&v["job"];
                            if job["operation"]=="enhancement" && job["engine"]=="enhancement" && job.get("input_image").is_none()
                                && assets.try_send(json!({"id":0,"op":"claim","token":v["token"],"job":job})).is_ok(){
                                enhancing=true;accepted=false;busy=true;last_folder=None;
                            }else{
                                deliver(&json!({"event":"studio_error","error":"Invalid or busy enhancement request"}).to_string());
                                deliver(&json!({"event":"task_exit","code":1}).to_string());
                            }
                        },
                        Some("mask") => {
                            if busy || masks.try_send(v["request"].clone()).is_err(){
                                deliver(&json!({"event":"mask_error","id":v["request"]["id"],"error":"Studio busy. Retry."}).to_string());
                            }
                        },
                        Some("init") => {
                            if std::env::args().any(|a|a=="--gallery"){deliver(&json!({"event":"browse"}).to_string());}
                            if std::env::args().any(|a|a=="--light") || (root.join("light.pref").exists() && !std::env::args().any(|a|a=="--dark")){deliver(&json!({"event":"light"}).to_string());}},
                        Some("model_folder")=>{let _=Command::new("explorer.exe").arg(root.parent().unwrap().join("Model/Library")).spawn();},
                        Some("preferences") => {
                            let file=root.join("models.json");
                            if let Some(data)=v.get("settings"){
                                if data.is_object() && fs::write(&file,data.to_string()).is_err(){deliver(&json!({"event":"notice","message":"Cannot persist model settings"}).to_string());}
                            }else if let Ok(bytes)=fs::read(file){
                                if let Ok(settings)=serde_json::from_slice::<Value>(&bytes){deliver(&json!({"event":"preferences","settings":settings}).to_string());}
                            }
                        },
                        Some("theme") => {let path=root.join("light.pref");if v["light"]==true{let _=fs::write(path,"light");}else{let _=fs::remove_file(path);}},
                        Some("fullscreen") => window.set_fullscreen(if window.fullscreen().is_some(){None}else{Some(tao::window::Fullscreen::Borderless(None))}),
                        Some(op @ ("backup"|"restore"|"batch"|"view_asset"|"transform_asset"|"list"|"gallery"|"favorite"|"detail"|"system"|"show"|"open"|"save")) => {
                            let mut cmd=Command::new(cpu());
                            cmd.args(["-I","-B","-X","utf8"]).arg(root.join("library.py")).arg(op)
                                .arg(v["key"].as_str().unwrap_or("")).arg(v["variant"].as_str().unwrap_or("")).creation_flags(NO_WINDOW);
                            let tx=proxy.clone();
                            thread::spawn(move||match cmd.output(){
                                Ok(out) if out.status.success()=>for line in String::from_utf8_lossy(&out.stdout).lines(){let _=tx.send_event(UiEvent::Data(line.into()));},
                                _=>send(&tx,json!({"event":"notice","message":"Library unavailable"}))
                            });
                        },
                        Some("stop_transform") if busy && !(enhancing && accepted) => {
                            if let Some(p)=&active_request {
                                if fs::write(p.join("stop.local"),b"stop").is_err(){
                                    deliver(&json!({"event":"notice","message":"Stop request failed"}).to_string());
                                }
                            }
                        },
                        Some("capabilities") if !busy => {busy=true;task(root.clone(),proxy.clone(),None);},
                        Some("generate") if !busy && v["job"]["operation"]!="enhancement" && v["job"]["engine"]!="enhancement" => {if let Some(job)=v.get("job") {busy=true;last_folder=None;task(root.clone(),proxy.clone(),Some(job.clone()));}},
                        Some("open_folder") => {if let Some(p)=&last_folder {let _=Command::new("explorer.exe").arg(p).spawn();}},
                        _=>deliver(&json!({"event":"notice","message":"Action tidak tersedia saat job aktif."}).to_string()),
                    }
                }
            },
            Event::UserEvent(UiEvent::Data(s)) => {
                if let Ok(v)=serde_json::from_str::<Value>(&s) {
                    if enhancing && v["event"]=="job_started" {accepted=true;}
                    if v["event"]=="request_folder" {
                        active_request=v["folder"].as_str().map(PathBuf::from).filter(|p| p.parent()==Some(root.join("studio-requests").as_path()));
                    }
                    if matches!(v.get("event").and_then(Value::as_str),Some("request_folder"|"job_started"|"images")) {last_folder=v.get("folder").and_then(Value::as_str).map(PathBuf::from);}
                }
                deliver(&s);
            },
            Event::UserEvent(UiEvent::Done(code))=>{active_request=None;busy=false;enhancing=false;accepted=false;deliver(&json!({"event":"task_exit","code":code}).to_string());},
            _=>{}
        }
    });
}


