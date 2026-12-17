//! The question before a risky step: a topmost Allow / Deny box on a thread
//! of its own, so the session goes on and Esc twice still stops everything.
//! Deny is the default button, so a key meant for another window can not
//! approve a step. What it says is decided in `freefall_client_core::confirm`.

use std::cell::RefCell;
use std::ffi::c_void;
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, AtomicIsize, Ordering};
use std::sync::mpsc::{Receiver, Sender, channel};
use std::time::Duration;

use freefall_client_core::confirm::{Confirmer, message};
use windows::Win32::Foundation::{HWND, LPARAM, LRESULT, WPARAM};
use windows::Win32::System::Threading::GetCurrentThreadId;
use windows::Win32::UI::WindowsAndMessaging::{
    CallNextHookEx, HCBT_ACTIVATE, IDCANCEL, IDOK, MB_DEFBUTTON2, MB_ICONWARNING, MB_OKCANCEL, MB_SETFOREGROUND,
    MB_TOPMOST, MessageBoxW, PostMessageW, SetDlgItemTextW, SetWindowsHookExW, UnhookWindowsHookEx, WH_CBT, WM_CLOSE,
};
use windows::core::{HSTRING, w};

/// The box's title, also how the end-to-end test finds it.
pub const TITLE: &str = "Freefall: allow this step?";

/// One box, shared by the session and the thread that shows it.
#[derive(Default)]
struct Shown {
    hwnd: AtomicIsize,
    cancelled: AtomicBool,
}

impl Shown {
    fn close(&self) {
        let hwnd = self.hwnd.load(Ordering::SeqCst);
        if hwnd != 0 {
            // SAFETY: a posted message; a window that is gone is an error we ignore.
            // WM_CLOSE on a box with a Cancel button answers Cancel (Deny).
            unsafe {
                let _ = PostMessageW(Some(HWND(hwnd as *mut c_void)), WM_CLOSE, WPARAM(0), LPARAM(0));
            }
        }
    }
}

thread_local! {
    static BOX: RefCell<Option<Arc<Shown>>> = const { RefCell::new(None) };
}

/// Runs on the box's thread when it is first activated: name the buttons,
/// and close it at once if it was cancelled before it appeared.
unsafe extern "system" fn on_activate(code: i32, wparam: WPARAM, lparam: LPARAM) -> LRESULT {
    if code == HCBT_ACTIVATE as i32
        && let Some(shown) = BOX.with(|b| b.borrow().clone())
        && shown.hwnd.swap(wparam.0 as isize, Ordering::SeqCst) == 0
    {
        let hwnd = HWND(wparam.0 as *mut c_void);
        // SAFETY: for HCBT_ACTIVATE, wparam is the window being activated, on this thread.
        unsafe {
            let _ = SetDlgItemTextW(hwnd, IDOK.0, w!("Allow"));
            let _ = SetDlgItemTextW(hwnd, IDCANCEL.0, w!("Deny"));
        }
        if shown.cancelled.load(Ordering::SeqCst) {
            shown.close();
        }
    }
    // SAFETY: always pass the event on.
    unsafe { CallNextHookEx(None, code, wparam, lparam) }
}

/// Show the box and wait for its answer. Any failure is a no.
fn show(text: &str, shown: Arc<Shown>) -> bool {
    BOX.with(|b| *b.borrow_mut() = Some(shown.clone()));
    // SAFETY: the hook is for this thread only and removed before it ends.
    let answer = unsafe {
        let hook = SetWindowsHookExW(WH_CBT, Some(on_activate), None, GetCurrentThreadId());
        let Ok(hook) = hook else { return false };
        let answer = MessageBoxW(
            None,
            &HSTRING::from(text),
            &HSTRING::from(TITLE),
            MB_OKCANCEL | MB_DEFBUTTON2 | MB_ICONWARNING | MB_TOPMOST | MB_SETFOREGROUND,
        );
        let _ = UnhookWindowsHookEx(hook);
        answer
    };
    shown.hwnd.store(0, Ordering::SeqCst);
    answer == IDOK && !shown.cancelled.load(Ordering::SeqCst)
}

pub struct AskBox {
    tx: Sender<(String, bool)>,
    rx: Receiver<(String, bool)>,
    current: Option<Arc<Shown>>,
}

impl Default for AskBox {
    fn default() -> Self {
        let (tx, rx) = channel();
        AskBox { tx, rx, current: None }
    }
}

impl Confirmer for AskBox {
    fn ask(&mut self, id: &str, summary: &str, wait: Duration) {
        self.cancel();
        let shown = Arc::new(Shown::default());
        self.current = Some(shown.clone());
        let (tx, id, text) = (self.tx.clone(), id.to_string(), message(summary, wait));
        let failed = (self.tx.clone(), id.clone());
        let thread = std::thread::Builder::new()
            .name("freefall-confirm".into())
            .spawn(move || {
                let _ = tx.send((id, show(&text, shown)));
            });
        if thread.is_err() {
            let _ = failed.0.send((failed.1, false));
        }
    }

    fn poll(&mut self) -> Option<(String, bool)> {
        self.rx.try_recv().ok()
    }

    fn cancel(&mut self) {
        if let Some(shown) = self.current.take() {
            shown.cancelled.store(true, Ordering::SeqCst);
            shown.close();
        }
    }
}

impl Drop for AskBox {
    fn drop(&mut self) {
        self.cancel();
    }
}
