//! 接続先の選択ペインに見える Web リンクだけを手元で開く。
use super::movement::Target;
use super::*;
use crate::app::actions::{safe_web_url, url_byte_range};
use crate::protocol::PaneSurfaceFrame;

pub(super) const KEYS: &str = "asdfghlqwertyuiopzxcvbnm123456789";

fn valid(url: &str) -> bool {
    safe_web_url(url).is_some()
        && url.len() <= 8192
        && !url.chars().any(|c| {
            c.is_control()
                || c.is_whitespace()
                || matches!(c, '\u{202a}'..='\u{202e}' | '\u{2066}'..='\u{2069}')
        })
}

pub(super) fn visible(surface: &PaneSurfaceFrame, pane: &str) -> Vec<String> {
    let Some(pane) = surface
        .panes
        .iter()
        .find(|p| p.pane_id == pane && p.focused)
    else {
        return Vec::new();
    };
    let rect = pane.inner_rect;
    let frame = &surface.frame;
    let mut found = Vec::new();
    let mut seen = HashSet::new();
    let mut add = |url: &str| {
        if valid(url) && seen.insert(url.to_owned()) {
            found.push(url.to_owned());
        }
    };
    let mut next = String::new();
    for y in (rect.y..rect.y.saturating_add(rect.height).min(frame.height)).rev() {
        let start = usize::from(y) * usize::from(frame.width) + usize::from(rect.x);
        let Some(cells) = frame.cells.get(start..start + usize::from(rect.width)) else {
            continue;
        };
        let mut line = String::new();
        for cell in cells {
            if let Some(url) = cell
                .hyperlink
                .and_then(|i| frame.hyperlinks.get(i as usize))
            {
                add(url);
            }
            if !cell.skip {
                line.push_str(&cell.symbol);
            }
        }
        // 折り返しを結合した候補と、元の一行の両方を残す。
        let wrapped = !line.ends_with(char::is_whitespace);
        let mut joined = line.clone();
        if wrapped && !next.is_empty() && joined.len() + next.len() <= 8192 {
            joined.push_str(&next);
        }
        for text in [&joined, &line] {
            for word in text.split_whitespace() {
                if let Some(range) = word.find("http").and_then(|at| url_byte_range(word, at)) {
                    add(&word[range]);
                }
            }
            if joined == line {
                break;
            }
        }
        next = joined
            .split_whitespace()
            .next()
            .unwrap_or_default()
            .to_owned();
    }
    found
}

impl ClientShellState {
    pub(super) fn homerow_links(&mut self) {
        let Some(target) = self
            .focused_pane_id()
            .and_then(|id| Target::new(self, &self.active_endpoint_id, &id))
        else {
            return;
        };
        let Some(surface) = self
            .pane_surface
            .as_ref()
            .filter(|s| s.boot_id == target.boot)
        else {
            self.set_endpoint_error("Waiting for the selected pane");
            return;
        };
        let lines = visible(surface, &target.pane);
        if lines.is_empty() {
            self.homerow_popup("files");
        } else {
            self.overlay = Some(ClientShellOverlay::HomerowMenu(Menu {
                title: format!(
                    "Open which link or file? · {}",
                    self.endpoint_label(&target.endpoint)
                ),
                lines,
                index: 0,
                links: Some(target),
            }));
        }
    }

    pub(super) fn follow_homerow_link(
        &mut self,
        key: &TerminalKey,
        outcome: &mut ClientShellInput,
    ) {
        let Some(ClientShellOverlay::HomerowMenu(menu)) = self.overlay.take() else {
            return;
        };
        let Some(target) = &menu.links else { return };
        if target.endpoint != self.active_endpoint_id
            || target.snapshot(self).is_none()
            || self.focused_pane_id().as_ref() != Some(&target.pane)
        {
            self.set_endpoint_error("The selected pane changed");
            return;
        }
        let key = reach::ascii_alias(key).unwrap_or_else(|| key.clone());
        let index = match key.code {
            KeyCode::Tab => {
                self.homerow_popup("files");
                return;
            }
            KeyCode::Enter => Some(menu.index),
            KeyCode::Char(c) if key.modifiers.is_empty() => KEYS.find(c),
            _ => None,
        };
        if let Some(url) = index.and_then(|i| menu.lines.get(i)).filter(|u| valid(u)) {
            outcome
                .actions
                .push(ClientShellAction::OpenSafeWebUrl(url.clone()));
        }
    }
}
