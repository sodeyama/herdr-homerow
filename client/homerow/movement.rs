//! 移動中は選択だけを変える。決定するまで各サーバーの既読状態は変えない。
use super::*;
use crossterm::event::KeyModifiers;
use std::time::Instant;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) enum Step {
    PreviousTab,
    NextAgent,
    PreviousAgent,
    NextTab,
}

impl Step {
    pub(super) fn from_popup(command: &str) -> Option<Self> {
        let (path, direction) = command
            .strip_prefix("exec python3 ")?
            .rsplit_once(" move ")?;
        if !path
            .trim_end_matches('\'')
            .ends_with("/sodeyama.homerow/homerow.py")
        {
            return None;
        }
        Some(match direction {
            "previous-tab" => Self::PreviousTab,
            "next-agent" => Self::NextAgent,
            "previous-agent" => Self::PreviousAgent,
            "next-tab" => Self::NextTab,
            _ => return None,
        })
    }

    fn index(self, current: usize, len: usize) -> usize {
        match self {
            Self::PreviousAgent | Self::PreviousTab => (current + len - 1) % len,
            _ => (current + 1) % len,
        }
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub(super) struct Target {
    pub(super) endpoint: ClientEndpointId,
    pub(super) boot: String,
    pub(super) pane: String,
    pub(super) tab: Option<String>,
}

impl Target {
    pub(super) fn new(
        shell: &ClientShellState,
        endpoint: &ClientEndpointId,
        pane: &str,
    ) -> Option<Self> {
        Some(Self {
            endpoint: endpoint.clone(),
            boot: shell.endpoint_boot_id(endpoint)?.to_owned(),
            pane: pane.to_owned(),
            tab: None,
        })
    }

    pub(super) fn snapshot<'a>(
        &self,
        shell: &'a ClientShellState,
    ) -> Option<&'a ClientShellSnapshot> {
        let snapshot = shell
            .endpoints
            .iter()
            .find(|ep| {
                ep.endpoint_id == self.endpoint && ep.status == ClientEndpointStatus::Online
            })?
            .snapshot
            .as_deref()?;
        (snapshot.boot_id == self.boot
            && snapshot.panes.iter().any(|p| {
                p.pane_id == self.pane && self.tab.as_ref().is_none_or(|tab| *tab == p.tab_id)
            }))
        .then_some(snapshot)
    }

    fn step(&self, shell: &ClientShellState, direction: Step) -> Option<Self> {
        let snapshot = self.snapshot(shell)?;
        let here = snapshot.panes.iter().find(|p| p.pane_id == self.pane)?;
        if matches!(direction, Step::NextTab | Step::PreviousTab) {
            let tabs: Vec<_> = snapshot
                .tabs
                .iter()
                .filter(|t| t.workspace_id == here.workspace_id)
                .collect();
            let i = tabs.iter().position(|t| t.tab_id == here.tab_id)?;
            if tabs.len() == 1 {
                return Some(self.clone());
            }
            let id = &tabs[direction.index(i, tabs.len())].tab_id;
            let pane = snapshot.panes.iter().find(|p| &p.tab_id == id)?;
            return Some(Self {
                tab: Some(id.clone()),
                pane: pane.pane_id.clone(),
                ..self.clone()
            });
        }

        // 単体ではプラグインの番号順を保つ。複数台では表示用の通し番号に合わせる。
        let sort = if shell.multi_endpoint_active() {
            shell.config.agent_panel_sort
        } else {
            crate::config::AgentPanelSortConfig::Spaces
        };
        let agents = aggregate_navigation::online_agent_targets(
            &shell.endpoints,
            &shell.active_endpoint_id,
            sort,
        );
        if agents.is_empty() {
            return Some(self.clone());
        }
        let position = agents
            .iter()
            .position(|a| a.endpoint_id == self.endpoint && a.pane_id == self.pane);
        let index = if let Some(i) = position {
            direction.index(i, agents.len())
        } else {
            // エージェントのないタブからは進行方向で最も近い行を選ぶ。
            let back = direction == Step::PreviousAgent;
            let order = |endpoint: &ClientEndpointId, pane_id: &str| {
                let i = shell
                    .endpoints
                    .iter()
                    .position(|ep| ep.endpoint_id == *endpoint)?;
                let snap = shell.endpoints[i].snapshot.as_deref()?;
                let pane = snap.panes.iter().find(|p| p.pane_id == pane_id)?;
                Some((i, snap.tabs.iter().position(|t| t.tab_id == pane.tab_id)?))
            };
            let now = order(&self.endpoint, &self.pane)?;
            let mut candidates = agents.iter().enumerate().filter(|(_, a)| {
                order(&a.endpoint_id, &a.pane_id).is_some_and(|pos| {
                    if back {
                        pos <= now
                    } else {
                        pos >= now
                    }
                })
            });
            if back {
                candidates.next_back().map_or(agents.len() - 1, |(i, _)| i)
            } else {
                candidates.next().map_or(0, |(i, _)| i)
            }
        };
        let next = &agents[index];
        Self::new(shell, &next.endpoint_id, &next.pane_id)
    }
}

#[derive(Debug)]
pub(in crate::client::shell) struct Preview {
    pub(super) target: Target,
    pub(super) text: String,
    pub(super) refresh: Instant,
    original_scroll: usize,
}

impl ClientShellState {
    pub(super) fn move_homerow(&mut self, step: Step) {
        let (current, original_scroll) = match self.overlay.as_ref() {
            Some(ClientShellOverlay::Homerow(preview)) => {
                (Some(preview.target.clone()), preview.original_scroll)
            }
            _ => (
                self.focused_pane_id()
                    .and_then(|id| Target::new(self, &self.active_endpoint_id, &id)),
                self.agent_scroll,
            ),
        };
        let Some(target) = current.and_then(|at| at.step(self, step)) else {
            self.agent_scroll = original_scroll;
            self.overlay = None;
            self.set_endpoint_error("homerow: target no longer available");
            return;
        };
        self.reveal_endpoint_agent(&target.endpoint, &target.pane, self.hits.agent_body.height);
        self.overlay = Some(ClientShellOverlay::Homerow(Preview {
            target,
            original_scroll,
            text: String::new(),
            refresh: Instant::now(),
        }));
    }

    pub(in crate::client::shell) fn homerow_key(
        &mut self,
        key: &TerminalKey,
        outcome: &mut ClientShellInput,
    ) {
        let step = match key.code {
            KeyCode::Up => Some(Step::PreviousAgent),
            KeyCode::Down => Some(Step::NextAgent),
            KeyCode::Left => Some(Step::PreviousTab),
            KeyCode::Right => Some(Step::NextTab),
            _ => self
                .config
                .homerow
                .shortcuts
                .iter()
                .find_map(|(keys, action)| match action {
                    Jump::Move(direction) if keys.matches_prefix_key(key) => Some(*direction),
                    _ => None,
                }),
        };
        outcome.repaint = true;
        if let Some(direction) = step {
            self.move_homerow(direction);
            return;
        }
        let cancel = matches!(key.code, KeyCode::Char('q' | 'ｑ'))
            || key.code == KeyCode::Char('c') && key.modifiers.contains(KeyModifiers::CONTROL);
        if !cancel && !matches!(key.code, KeyCode::Esc | KeyCode::Enter) {
            return;
        }
        let Some(ClientShellOverlay::Homerow(preview)) = self.overlay.take() else {
            return;
        };
        let target = preview.target;
        if cancel || target.snapshot(self).is_none() {
            self.agent_scroll = preview.original_scroll;
            if !cancel {
                self.set_endpoint_error("homerow: target no longer available");
            }
            return;
        }
        let focus = match target.tab {
            Some(tab) => ClientEndpointFocusTarget::Tab(tab),
            None => ClientEndpointFocusTarget::Pane(target.pane),
        };
        self.focus_or_activate(target.endpoint, focus, outcome);
    }
}
