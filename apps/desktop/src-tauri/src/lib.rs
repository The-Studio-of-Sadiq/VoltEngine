use std::net::TcpListener;
use std::path::PathBuf;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Mutex;

use tauri::{Emitter, Manager, RunEvent};
use tauri_plugin_log::{Target, TargetKind};
use tauri_plugin_shell::process::{CommandChild, CommandEvent};
use tauri_plugin_shell::ShellExt;

struct SidecarState {
    api_base_url: String,
    api_token: String,
    child: Mutex<Option<CommandChild>>,
    shutting_down: AtomicBool,
    last_error: Mutex<Option<String>>,
}

#[derive(Clone, serde::Serialize)]
struct SidecarTerminatedPayload {
    code: Option<i32>,
    signal: Option<i32>,
    message: String,
}

#[tauri::command]
fn api_base_url(state: tauri::State<'_, SidecarState>) -> String {
    state.api_base_url.clone()
}

#[tauri::command]
fn api_token(state: tauri::State<'_, SidecarState>) -> String {
    state.api_token.clone()
}

/// Per-launch API token (H10): generated once per app start, passed to the
/// sidecar via VOLTENGINE_API_TOKEN and handed to the webview through the
/// `api_token` command so the UI can attach X-VoltEngine-Token. The sidecar
/// binds loopback only; the span of the token is this process lifetime.
fn generate_api_token() -> String {
    use std::time::{SystemTime, UNIX_EPOCH};
    let nanos = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_nanos())
        .unwrap_or(0);
    let mut state = nanos ^ ((std::process::id() as u128) << 64) ^ 0x9E37_79B9_7F4A_7C15u128;
    let mut out = String::with_capacity(32);
    for _ in 0..32 {
        state ^= state << 13;
        state ^= state >> 7;
        state ^= state << 17;
        out.push_str(&format!("{:x}", (state & 0xf) as u64));
    }
    out
}

#[tauri::command]
fn sidecar_error(state: tauri::State<'_, SidecarState>) -> Option<String> {
    state.last_error.lock().unwrap().clone()
}

fn pick_free_port() -> Result<u16, String> {
    let listener = TcpListener::bind("127.0.0.1:0")
        .map_err(|err| format!("Failed to bind ephemeral localhost port: {err}"))?;
    let port = listener
        .local_addr()
        .map_err(|err| format!("Failed to read ephemeral port: {err}"))?
        .port();
    drop(listener);
    Ok(port)
}

#[cfg(not(debug_assertions))]
fn normalize_path(path: PathBuf) -> PathBuf {
    #[cfg(windows)]
    {
        let raw = path.to_string_lossy();
        if let Some(stripped) = raw.strip_prefix(r"\\?\") {
            return PathBuf::from(stripped);
        }
    }
    path
}

fn spawn_sidecar(app: &tauri::AppHandle, port: u16) -> Result<(), String> {
    let port_str = port.to_string();
    let api_token = app.state::<SidecarState>().api_token.clone();

    #[cfg(debug_assertions)]
    let (command, standards_dir) = {
        let repo_root = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .ancestors()
            .nth(3)
            .ok_or_else(|| "Failed to locate repository root from CARGO_MANIFEST_DIR".to_string())?
            .to_path_buf();
        let python_exe = if cfg!(windows) {
            repo_root.join(".venv").join("Scripts").join("python.exe")
        } else {
            repo_root.join(".venv").join("bin").join("python")
        };
        let standards = repo_root.join("standards");
        let cmd = app
            .shell()
            .command(&python_exe)
            .args(["-m", "voltengine.api.app"])
            .env("VOLTENGINE_PORT", &port_str)
            .env("VOLTENGINE_API_TOKEN", &api_token)
            .env("VOLTENGINE_STANDARDS", standards.to_string_lossy().as_ref());
        (cmd, standards)
    };

    #[cfg(not(debug_assertions))]
    let (command, standards_dir) = {
        let resource_dir = app
            .path()
            .resource_dir()
            .map_err(|err| format!("Failed to resolve Tauri resource_dir: {err}"))?;
        let standards = normalize_path(resource_dir.join("standards"));
        let sidecar_name = if cfg!(windows) {
            "voltengine-api.exe"
        } else {
            "voltengine-api"
        };
        let sidecar_exe = normalize_path(resource_dir.join("sidecar").join(sidecar_name));
        if !sidecar_exe.is_file() {
            return Err(format!(
                "Bundled solver sidecar not found at {}",
                sidecar_exe.display()
            ));
        }
        log::info!("Using bundled sidecar executable: {}", sidecar_exe.display());
        let cmd = app
            .shell()
            .command(&sidecar_exe)
            .env("VOLTENGINE_PORT", &port_str)
            .env("VOLTENGINE_API_TOKEN", &api_token)
            .env("VOLTENGINE_STANDARDS", standards.to_string_lossy().as_ref());
        (cmd, standards)
    };

    log::info!(
        "Spawning VoltEngine solver sidecar on 127.0.0.1:{port_str} (VOLTENGINE_STANDARDS={})",
        standards_dir.display()
    );

    let (mut rx, child) = command
        .spawn()
        .map_err(|err| format!("Failed to spawn solver sidecar: {err}"))?;

    let state = app.state::<SidecarState>();
    *state.child.lock().unwrap() = Some(child);

    let app_handle = app.clone();
    tauri::async_runtime::spawn(async move {
        while let Some(event) = rx.recv().await {
            match event {
                CommandEvent::Stdout(bytes) => {
                    let line = String::from_utf8_lossy(&bytes);
                    let trimmed = line.trim_end();
                    if !trimmed.is_empty() {
                        log::info!("[sidecar] {trimmed}");
                    }
                }
                CommandEvent::Stderr(bytes) => {
                    let line = String::from_utf8_lossy(&bytes);
                    let trimmed = line.trim_end();
                    if !trimmed.is_empty() {
                        log::warn!("[sidecar] {trimmed}");
                    }
                }
                CommandEvent::Error(err) => {
                    log::error!("[sidecar error] {err}");
                    let state = app_handle.state::<SidecarState>();
                    if !state.shutting_down.load(Ordering::SeqCst) {
                        let msg = format!("Solver sidecar error: {err}");
                        *state.last_error.lock().unwrap() = Some(msg.clone());
                        let _ = app_handle.emit(
                            "sidecar-terminated",
                            SidecarTerminatedPayload {
                                code: None,
                                signal: None,
                                message: msg,
                            },
                        );
                    }
                }
                CommandEvent::Terminated(payload) => {
                    let state = app_handle.state::<SidecarState>();
                    *state.child.lock().unwrap() = None;
                    if state.shutting_down.load(Ordering::SeqCst) {
                        log::info!(
                            "Solver sidecar exited during shutdown (code={:?}, signal={:?})",
                            payload.code,
                            payload.signal
                        );
                    } else {
                        let msg = match payload.code {
                            Some(code) => format!("Solver sidecar exited unexpectedly (code {code})."),
                            None => "Solver sidecar terminated unexpectedly.".to_string(),
                        };
                        log::error!("{msg} (signal={:?})", payload.signal);
                        *state.last_error.lock().unwrap() = Some(msg.clone());
                        let _ = app_handle.emit(
                            "sidecar-terminated",
                            SidecarTerminatedPayload {
                                code: payload.code,
                                signal: payload.signal,
                                message: msg,
                            },
                        );
                    }
                }
                _ => {}
            }
        }
    });

    Ok(())
}

fn kill_sidecar(app: &tauri::AppHandle) {
    let state = app.state::<SidecarState>();
    state.shutting_down.store(true, Ordering::SeqCst);
    let child = state.child.lock().unwrap().take();
    if let Some(child) = child {
        let pid = child.pid();
        log::info!("Stopping solver sidecar process tree (pid={pid})");
        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            const CREATE_NO_WINDOW: u32 = 0x0800_0000;
            let _ = std::process::Command::new("taskkill")
                .args(["/PID", &pid.to_string(), "/T", "/F"])
                .creation_flags(CREATE_NO_WINDOW)
                .output();
        }
        let _ = child.kill();
    }
}

/// Local-first crash capture (H3): append Rust panics to
/// `voltengine-panic.log` in the app log dir. No telemetry leaves the machine.
fn install_panic_hook(app: &tauri::AppHandle) {
    let Ok(log_dir) = app.path().app_log_dir() else {
        return;
    };
    let crash_log = log_dir.join("voltengine-panic.log");
    std::panic::set_hook(Box::new(move |info| {
        use std::io::Write;
        let payload = if let Some(s) = info.payload().downcast_ref::<&str>() {
            s.to_string()
        } else if let Some(s) = info.payload().downcast_ref::<String>() {
            s.clone()
        } else {
            "unknown panic payload".to_string()
        };
        let location = info
            .location()
            .map(|l| format!("{}:{}:{}", l.file(), l.line(), l.column()))
            .unwrap_or_else(|| "unknown location".to_string());
        let when = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .map(|d| d.as_secs())
            .unwrap_or(0);
        let line = format!("[{when}] panic at {location}: {payload}\n");
        if let Ok(mut f) = std::fs::OpenOptions::new()
            .create(true)
            .append(true)
            .open(&crash_log)
        {
            let _ = f.write_all(line.as_bytes());
        }
        eprintln!("{line}");
    }));
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let port = pick_free_port().expect("failed to pick free localhost port");
    let api_base = format!("http://127.0.0.1:{port}");
    let launch_token = generate_api_token();

    tauri::Builder::default()
        .plugin(
            tauri_plugin_log::Builder::new()
                .targets([
                    Target::new(TargetKind::Stdout),
                    Target::new(TargetKind::LogDir { file_name: None }),
                ])
                .build(),
        )
        .plugin(tauri_plugin_shell::init())
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_fs::init())
        .manage(SidecarState {
            api_base_url: api_base,
            api_token: launch_token,
            child: Mutex::new(None),
            shutting_down: AtomicBool::new(false),
            last_error: Mutex::new(None),
        })
        .invoke_handler(tauri::generate_handler![api_base_url, api_token, sidecar_error])
        .setup(move |app| {
            install_panic_hook(app.handle());
            if let Err(err) = spawn_sidecar(app.handle(), port) {
                log::error!("{err}");
                let state = app.state::<SidecarState>();
                *state.last_error.lock().unwrap() = Some(err.clone());
                let _ = app.handle().emit(
                    "sidecar-terminated",
                    SidecarTerminatedPayload {
                        code: None,
                        signal: None,
                        message: err,
                    },
                );
            }
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error while building VoltEngine desktop application")
        .run(|app_handle, event| match event {
            RunEvent::ExitRequested { .. } | RunEvent::Exit => {
                kill_sidecar(app_handle);
            }
            _ => {}
        });
}
