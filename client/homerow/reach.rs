//! 接続先に登録したポップアップだけを起動する。マシンを切り替えず、入力先を守る。
use super::movement::Target;
use super::*;
use crate::api::schema::{Method, PluginPaneOpenParams, Request};
use std::time::{Duration, Instant};

pub(super) fn ascii_alias(key: &TerminalKey) -> Option<TerminalKey> {
    let KeyCode::Char(c) = key.code else {
        return None;
    };
    let ascii = match c {
        '　' => ' ',
        '、' => ',',
        '。' => '.',
        '・' => '/',
        '！'..='～' => char::from_u32(c as u32 - 0xfee0)?,
        _ => return None,
    };
    Some(TerminalKey::new(KeyCode::Char(ascii), key.modifiers))
}

pub(super) struct Popup {
    target: Target,
    action: &'static str,
    pending: Option<std::thread::JoinHandle<bool>>,
}

fn open(target: &Target, action: &str, labels: String) -> bool {
    let request = Request {
        id: "homerow-popup".into(),
        method: Method::PluginPaneOpen(PluginPaneOpenParams {
            plugin_id: "sodeyama.homerow.remote".into(),
            entrypoint: action.into(),
            placement: None,
            width: None,
            height: None,
            workspace_id: None,
            // Herdr の popup は常にアクティブペインを対象とする。起動側で ID を再照合する。
            target_pane_id: None,
            direction: None,
            cwd: None,
            focus: true,
            env: HashMap::from([
                ("HOMEROW_PANE".into(), target.pane.clone()),
                ("HOMEROW_LABELS".into(), labels),
            ]),
        }),
    };
    preview::with_client(target, |client| {
        let reply = client
            .request_value_with_timeout(&request, Duration::from_secs(4))
            .ok()?;
        Some(reply.pointer("/result/type")?.as_str()? == "ok")
    })
    .unwrap_or(false)
}

impl ClientShellState {
    pub(super) fn homerow_popup(&mut self, action: &'static str) {
        let Some(target) = self
            .focused_pane_id()
            .and_then(|p| Target::new(self, &self.active_endpoint_id, &p))
        else {
            return;
        };
        if target.endpoint.is_local() || self.homerow_reader.popup.is_some() {
            return;
        }
        self.popup_pending = true;
        self.popup_pending_deadline = Some(Instant::now() + Duration::from_secs(10));
        self.homerow_reader.popup = Some(Popup {
            target,
            action,
            pending: None,
        });
    }

    fn remote_labels(&self) -> String {
        let targets = aggregate_navigation::online_agent_targets(
            &self.endpoints,
            &self.active_endpoint_id,
            self.config.agent_panel_sort,
        );
        let labels: HashMap<_, _> = targets
            .iter()
            .enumerate()
            .filter(|(_, t)| t.endpoint_id == self.active_endpoint_id)
            .filter_map(|(i, t)| {
                let label = self
                    .config
                    .homerow
                    .agent_label(Some(i))
                    .filter(|s| !s.is_empty())?;
                Some((&t.pane_id, label))
            })
            .collect();
        serde_json::to_string(&labels).unwrap_or_else(|_| "{}".into())
    }

    pub(super) fn tick_homerow_popup(&mut self, now: Instant, busy: bool) -> bool {
        let Some(mut popup) = self.homerow_reader.popup.take() else {
            return false;
        };
        let current = popup.target.endpoint == self.active_endpoint_id
            && popup.target.snapshot(self).is_some()
            && self.focused_pane_id().as_ref() == Some(&popup.target.pane);
        if let Some(task) = popup.pending.take() {
            if !task.is_finished() {
                popup.pending = Some(task);
                self.homerow_reader.popup = Some(popup);
                return false;
            }
            if !self.popup_pending || !current {
                return false;
            }
            if task.join().unwrap_or(false) {
                self.popup_pending_deadline = Some(now + Duration::from_secs(1));
                return false;
            }
        } else if current && self.popup_pending {
            if busy {
                self.homerow_reader.popup = Some(popup);
                return false;
            }
            let target = popup.target.clone();
            let labels = self.remote_labels();
            let action = popup.action;
            popup.pending = crate::thread_spawn::spawn_named("homerow-popup", move || {
                open(&target, action, labels)
            })
            .ok();
            if popup.pending.is_some() {
                self.homerow_reader.popup = Some(popup);
                return false;
            }
        }
        self.popup_pending = false;
        self.popup_pending_deadline = None;
        if current {
            self.set_endpoint_error(
                "Reach unavailable · check the sodeyama.homerow.remote plugin on this machine",
            );
        }
        current
    }
}
