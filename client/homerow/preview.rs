use super::*;
use ratatui::widgets::{Clear, Widget};

impl ClientShellState {
    pub(in crate::client::shell) fn render_homerow(
        &self,
        buffer: &mut Buffer,
        area: Rect,
        view: &Preview,
    ) {
        if area.is_empty() {
            return;
        }
        Clear.render(area, buffer);
        let palette = &self.config.palette;
        let title = Style::default()
            .bg(palette.panel_bg)
            .fg(palette.accent)
            .add_modifier(Modifier::BOLD);
        let target = &view.target;
        let Some(snapshot) = target.snapshot(self) else {
            render::put_text(
                buffer,
                area.x,
                area.y,
                area.width,
                "Target unavailable · q cancel",
                title,
            );
            return;
        };
        let Some(pane) = snapshot.panes.iter().find(|p| p.pane_id == target.pane) else {
            return;
        };
        let workspace = snapshot
            .workspaces
            .iter()
            .find(|w| w.workspace_id == pane.workspace_id);
        let tab = snapshot.tabs.iter().find(|t| t.tab_id == pane.tab_id);
        let header = format!(
            " MOVE  {} · {} · {} ",
            self.endpoint_label(&target.endpoint),
            workspace.map_or("", |w| w.label.as_str()),
            tab.map_or("", |t| t.label.as_str())
        );
        render::put_text(buffer, area.x, area.y, area.width, &header, title);
        if area.height > 1 {
            let key = |step| {
                self.config
                    .homerow
                    .shortcuts
                    .iter()
                    .find_map(|(bindings, action)| {
                        (*action == Jump::Move(step))
                            .then(|| bindings.bindings.first()?.label.strip_prefix("prefix+"))?
                    })
                    .unwrap_or("?")
            };
            let footer = format!(
                " {}/{} agent   {}/{} tab   esc/enter go there   q cancel ",
                key(Step::NextAgent),
                key(Step::PreviousAgent),
                key(Step::PreviousTab),
                key(Step::NextTab)
            );
            render::put_text(
                buffer,
                area.x,
                area.bottom() - 1,
                area.width,
                &footer,
                title,
            );
        }
        // 矢印をこの画面だけに描き、他のクライアントのメタデータを変更しない。
        let rect = if self.multi_endpoint_active() {
            self.hits
                .endpoint_agents
                .iter()
                .find(|(_, e, p)| *e == target.endpoint && *p == target.pane)
                .map(|r| r.0)
        } else {
            self.hits
                .agents
                .iter()
                .find(|(_, p)| *p == target.pane)
                .map(|r| r.0)
        };
        if let Some(row) = rect {
            let x = (row.x..row.right())
                .find(|x| buffer[(*x, row.y)].symbol() == "[")
                .map_or(row.x, |x| x.saturating_sub(1).max(row.x));
            render::put_text(buffer, x, row.y, 1, "▶", title);
        }
    }
}
