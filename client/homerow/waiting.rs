//! 質問と完了を優先順に一巡する。表示後に完了が既読になっても前回の位置を起点にする。
use super::*;
use crate::api::schema::AgentStatus;

pub(in crate::client::shell) struct Stop {
    endpoint: ClientEndpointId,
    boot: String,
    pane: String,
    order: (u8, usize),
}

fn rank(status: AgentStatus) -> Option<u8> {
    match status {
        AgentStatus::Blocked => Some(0),
        AgentStatus::Done => Some(1),
        _ => None,
    }
}

impl ClientShellState {
    pub(super) fn homerow_waiting(&mut self, outcome: &mut ClientShellInput) {
        let rows: Vec<_> = aggregate_navigation::aggregate_agent_rows(
            &self.endpoints,
            &self.active_endpoint_id,
            self.config.agent_panel_sort,
        )
        .into_iter()
        .filter(|row| !row.endpoint.stale())
        .collect();
        let focused = self.focused_pane_id();
        let here = rows.iter().position(|row| {
            row.endpoint.endpoint_id == &self.active_endpoint_id
                && Some(&row.agent.pane_id) == focused.as_ref()
        });
        let start = here.and_then(|i| {
            let row = &rows[i];
            self.homerow_stop
                .as_ref()
                .filter(|s| {
                    s.endpoint == *row.endpoint.endpoint_id
                        && s.boot == row.endpoint.snapshot.boot_id
                        && s.pane == row.agent.pane_id
                })
                .map(|s| s.order)
                .or_else(|| rank(row.agent.agent_status).map(|r| (r, i)))
        });
        let next = rows
            .iter()
            .enumerate()
            .filter(|(i, _)| Some(*i) != here)
            .filter_map(|(i, row)| Some((rank(row.agent.agent_status)?, i)))
            .min_by_key(|&order| (start.is_some_and(|at| order <= at), order));
        let Some(order @ (_, index)) = next else {
            self.set_endpoint_error("No other agent is waiting");
            return;
        };
        let row = &rows[index];
        self.homerow_stop = Some(Stop {
            endpoint: row.endpoint.endpoint_id.clone(),
            boot: row.endpoint.snapshot.boot_id.clone(),
            pane: row.agent.pane_id.clone(),
            order,
        });
        self.handle_endpoint_navigation(KeybindAction::FocusAgent(index), outcome);
    }
}
