//! 手元の設定で割り当てた homerow と Reach の操作をマシンに合わせて振り分ける。
use super::*;
use crate::config::{ActionKeybinds, CustomCommandAction, Keybinds};
use crate::input::{KeybindAction, TerminalKey};
mod links;
mod menu;
mod movement;
mod preview;
mod reach;
mod waiting;
pub(super) use menu::Menu;
pub(super) use movement::Preview;
use movement::Step;
pub(super) use preview::Reader;
pub(super) use waiting::Stop;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Jump {
    Agent(usize),
    Tab(usize),
    Move(Step),
    Waiting,
    Help,
    Reach(&'static str),
    Links,
}

#[derive(Default)]
pub(super) struct Bindings {
    shortcuts: Vec<(ActionKeybinds, Jump)>,
    agent_labels: Vec<String>,
    tab_labels: Vec<String>,
    help: Vec<String>,
}

impl Bindings {
    pub(super) fn new(keys: &Keybinds) -> Self {
        let mut result = Self::default();
        // サーバーの公開するコマンド ID は接続先ごとに異なる。ローカルの解決済み設定だけを読む。
        for command in &keys.custom_commands {
            if command.action == CustomCommandAction::Popup {
                if let Some(step) = Step::from_popup(&command.command) {
                    result
                        .shortcuts
                        .push((command.bindings.clone(), Jump::Move(step)));
                }
                continue;
            }
            if command.action != CustomCommandAction::PluginAction {
                continue;
            }
            if let Some(name) = command.command.strip_prefix("sodeyama.reach.") {
                let description = command.description.as_deref().unwrap_or(name);
                result
                    .help
                    .push(menu::entry(&command.bindings, description));
                let action = match name {
                    "compact" => Jump::Reach("compact"),
                    "say" => Jump::Reach("say"),
                    "delegate" => Jump::Reach("delegate"),
                    "open" => Jump::Links,
                    _ => continue,
                };
                result.shortcuts.push((command.bindings.clone(), action));
                continue;
            }
            let Some(id) = command.command.strip_prefix("sodeyama.homerow.") else {
                continue;
            };
            if id == "help" {
                result
                    .shortcuts
                    .push((command.bindings.clone(), Jump::Help));
                continue;
            }
            if id == "next-waiting" {
                result
                    .shortcuts
                    .push((command.bindings.clone(), Jump::Waiting));
                continue;
            }
            let Some((kind, position)) = id.split_once('-') else {
                continue;
            };
            let Some(index) = position
                .parse::<usize>()
                .ok()
                .and_then(|n| n.checked_sub(1))
            else {
                continue;
            };
            let Some(key) = command.bindings.bindings.iter().find_map(|b| {
                let label = b.label.strip_prefix("prefix+")?;
                (label.len() == 1 && label.as_bytes()[0].is_ascii_alphanumeric()).then_some(label)
            }) else {
                continue;
            };
            let (labels, jump, label) = match kind {
                "agent" if index < 30 => (
                    &mut result.agent_labels,
                    Jump::Agent(index),
                    format!("[{key}]"),
                ),
                "tab" if index < 12 => (&mut result.tab_labels, Jump::Tab(index), key.to_owned()),
                _ => continue,
            };
            if labels.len() <= index {
                labels.resize(index + 1, String::new());
            }
            labels[index] = label;
            result.shortcuts.push((command.bindings.clone(), jump));
        }
        // setup は、すでに同じ番号に移動する標準の数字キーをそのまま残す。
        for (native, labels, agent) in [
            (&keys.focus_agent, &mut result.agent_labels, true),
            (&keys.switch_tab, &mut result.tab_labels, false),
        ] {
            for binding in native {
                let Some(key) = binding.label.strip_prefix("prefix+") else {
                    continue;
                };
                let Some(index) = key.parse::<usize>().ok().and_then(|n| n.checked_sub(1)) else {
                    continue;
                };
                if let Some(label) = labels.get_mut(index).filter(|s| s.is_empty()) {
                    *label = if agent {
                        format!("[{key}]")
                    } else {
                        key.into()
                    };
                }
            }
        }
        result
    }

    pub(super) fn agent_label(&self, online_index: Option<usize>) -> Option<&str> {
        if self.agent_labels.is_empty() {
            return None;
        }
        Some(
            online_index
                .and_then(|i| self.agent_labels.get(i))
                .map_or("", String::as_str),
        )
    }

    pub(super) fn tab_label(&self, index: usize, label: String) -> String {
        match self.tab_labels.get(index).filter(|key| !key.is_empty()) {
            Some(key) if !label.strip_prefix(key).is_some_and(|s| s.starts_with(' ')) => {
                format!("{key} {label}")
            }
            _ => label,
        }
    }
}

impl ClientShellState {
    pub(super) fn homerow_prefix(
        &mut self,
        key: &TerminalKey,
        outcome: &mut ClientShellInput,
    ) -> bool {
        if self.config.keybinding_source != ClientShellKeybindingSource::Local {
            return false;
        }
        let lookup = |key: &TerminalKey| {
            self.config
                .homerow
                .shortcuts
                .iter()
                .find_map(|(keys, jump)| keys.matches_prefix_key(key).then_some(*jump))
        };
        // 明示的に割り当てた全角キーを優先する。通常の文字入力には触れない。
        let alias = reach::ascii_alias(key);
        let exact = lookup(key);
        let Some(jump) = exact.or_else(|| {
            let alias = alias.as_ref()?;
            if crate::input::resolve_prefix_binding(&self.config.keybinds.keybinds, key).is_some() {
                return None;
            }
            lookup(alias)
                .filter(|j| matches!(j, Jump::Help | Jump::Reach(_) | Jump::Links | Jump::Waiting))
        }) else {
            return false;
        };
        match jump {
            Jump::Move(step) => self.move_homerow(step),
            Jump::Help if !self.active_endpoint_id.is_local() => self.homerow_help(),
            Jump::Reach(action) if !self.active_endpoint_id.is_local() => {
                self.homerow_popup(action)
            }
            Jump::Links if !self.active_endpoint_id.is_local() => self.homerow_links(),
            Jump::Help | Jump::Reach(_) | Jump::Links => {
                if exact.is_some() {
                    return false;
                }
                let Some(binding) = alias.as_ref().and_then(|key| {
                    crate::input::resolve_prefix_binding(&self.config.keybinds.keybinds, key)
                }) else {
                    return false;
                };
                self.record_binding(binding, outcome);
            }
            _ if !self.multi_endpoint_active() => return false,
            Jump::Waiting => self.homerow_waiting(outcome),
            Jump::Agent(index) => {
                self.handle_endpoint_navigation(KeybindAction::FocusAgent(index), outcome);
            }
            Jump::Tab(index) => {
                let tab = self.snapshot.as_deref().and_then(|s| {
                    s.tabs
                        .iter()
                        .filter(|t| Some(&t.workspace_id) == s.focused_workspace_id.as_ref())
                        .nth(index)
                        .map(|t| t.tab_id.clone())
                });
                if let Some(id) = tab {
                    self.focus_or_activate(
                        self.active_endpoint_id.clone(),
                        ClientEndpointFocusTarget::Tab(id),
                        outcome,
                    );
                }
            }
        }
        true
    }
}
