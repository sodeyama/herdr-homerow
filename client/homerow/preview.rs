//! プレビューの読み込みは一度に一件だけ行い、連打中は最後の行を優先する。
use super::movement::Target;
use super::*;
use crate::api::client::{ApiClient, ConnectionTarget};
use crate::api::schema::{
    Method, PaneLayoutParams, PaneReadParams, ReadFormat, ReadSource, Request,
};
use ratatui::widgets::{Clear, Widget};
use std::time::{Duration, Instant};

#[derive(Default)]
pub(in crate::client::shell) struct Reader {
    pending: Option<std::thread::JoinHandle<(Target, Option<Page>)>>,
    pub(super) popup: Option<reach::Popup>,
}

struct Page {
    pane: String,
    text: String,
}

pub(super) fn with_client<T>(
    target: &Target,
    send: impl FnOnce(ApiClient) -> Option<T>,
) -> Option<T> {
    let bridge;
    let client = match &target.endpoint {
        ClientEndpointId::Local => ApiClient::local(),
        ClientEndpointId::Ssh(id) => {
            // 登録された接続先以外には接続しない。サーバーが送ったラベルはコマンドに使わない。
            let profile = crate::client::endpoint::EndpointCatalog::load_profiles()
                .ok()?
                .into_iter()
                .find(|p| p.enabled && &p.id == id)?;
            bridge = crate::remote::SavedSshApiBridge::start(
                id.as_str(),
                &profile.target,
                &profile.session,
                true,
            )
            .ok()?;
            ApiClient::for_target(ConnectionTarget::SocketPath(
                bridge.socket_path().to_owned(),
            ))
        }
    };
    send(client)
}

fn read_pane(target: &Target) -> Option<Page> {
    with_client(target, |client| pane_text(target, client))
}

fn pane_text(target: &Target, client: ApiClient) -> Option<Page> {
    let request = |method| {
        client
            .request_value_with_timeout(
                &Request {
                    id: "homerow-preview".into(),
                    method,
                },
                Duration::from_secs(2),
            )
            .ok()
    };
    let pane_id = if let Some(tab) = &target.tab {
        let layout = request(Method::PaneLayout(PaneLayoutParams {
            pane_id: Some(target.pane.clone()),
        }))?;
        if layout.pointer("/result/layout/tab_id")?.as_str()? != tab {
            return None;
        }
        layout
            .pointer("/result/layout/focused_pane_id")?
            .as_str()?
            .to_owned()
    } else {
        target.pane.clone()
    };
    let page = request(Method::PaneRead(PaneReadParams {
        pane_id: pane_id.clone(),
        source: ReadSource::Visible,
        lines: None,
        format: ReadFormat::Text,
        strip_ansi: true,
        intent: Default::default(),
    }))?;
    let read = page.pointer("/result/read")?;
    if read.get("pane_id")?.as_str()? != pane_id
        || target
            .tab
            .as_ref()
            .is_some_and(|tab| read.get("tab_id").and_then(|v| v.as_str()) != Some(tab))
    {
        return None;
    }
    let text = read
        .get("text")?
        .as_str()?
        .trim_end()
        .chars()
        .filter(|c| !c.is_control() || *c == '\n')
        .collect();
    Some(Page {
        pane: pane_id,
        text,
    })
}

impl ClientShellState {
    pub(crate) fn tick_homerow(&mut self, now: Instant) -> bool {
        let available = matches!(&self.overlay, Some(ClientShellOverlay::Homerow(view))
            if view.target.snapshot(self).is_some());
        let pending = &mut self.homerow_reader.pending;
        let mut redraw = false;
        if pending.as_ref().is_some_and(|read| read.is_finished()) {
            let result = pending.take().and_then(|read| read.join().ok());
            if let (Some((target, page)), Some(ClientShellOverlay::Homerow(view))) =
                (result, &mut self.overlay)
            {
                if available && target == view.target {
                    if let Some(page) = page {
                        // 分割タブはサーバーが覚えているペインにカーソルも合わせる。
                        view.target.pane = page.pane;
                        view.text = page.text;
                    } else {
                        view.text = "Preview unavailable".into();
                    }
                    redraw = true;
                }
            }
        }
        // プレビューとポップアップは同じ接続先の API ソケットを同時に作れない。
        if self.homerow_reader.popup.is_some() {
            let busy = pending.is_some();
            return self.tick_homerow_popup(now, busy) || redraw;
        }
        if let Some(ClientShellOverlay::Homerow(view)) = &mut self.overlay {
            if available && pending.is_none() && now >= view.refresh {
                let target = view.target.clone();
                view.refresh =
                    now + Duration::from_secs(if target.endpoint.is_local() { 1 } else { 5 });
                *pending = crate::thread_spawn::spawn_named("herdr-homerow", move || {
                    let text = read_pane(&target);
                    (target, text)
                })
                .ok();
            }
        }
        redraw
    }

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
        let body = Style::default().fg(palette.text);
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
        let height = usize::from(area.height.saturating_sub(2));
        let lines = view.text.lines().rev().take(height).collect::<Vec<_>>();
        for (i, line) in lines.into_iter().rev().enumerate() {
            render::put_text(
                buffer,
                area.x,
                area.y + 1 + i as u16,
                area.width,
                line,
                body,
            );
        }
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
