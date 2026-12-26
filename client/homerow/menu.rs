//! 接続先の設定や端末に渡さずに、手元のショートカットを表示する。
use super::*;
use ratatui::widgets::{Clear, Widget};

#[derive(Debug)]
pub(in crate::client::shell) struct Menu {
    pub(super) title: String,
    pub(super) lines: Vec<String>,
    pub(super) index: usize,
    pub(super) links: Option<movement::Target>,
}

pub(super) fn entry(keys: &ActionKeybinds, name: &str) -> String {
    let key = keys
        .bindings
        .iter()
        .find_map(|b| b.label.strip_prefix("prefix+"))
        .unwrap_or("");
    format!("{key:<12} {name}")
}

impl ClientShellState {
    pub(super) fn homerow_help(&mut self) {
        let bindings = &self.config.homerow;
        let mut lines = vec![
            "agents, in sidebar order".into(),
            bindings.agent_labels.join(" "),
            "tabs of this workspace".into(),
            bindings.tab_labels.join(" "),
            String::new(),
        ];
        for (keys, jump) in &bindings.shortcuts {
            let meaning = match jump {
                Jump::Move(Step::NextAgent) => "next agent",
                Jump::Move(Step::PreviousAgent) => "previous agent",
                Jump::Move(Step::NextTab) => "next tab",
                Jump::Move(Step::PreviousTab) => "previous tab",
                Jump::Waiting => "next agent waiting for you",
                Jump::Help => "this overview",
                _ => continue,
            };
            lines.push(entry(keys, meaning));
        }
        lines.extend(bindings.help.iter().cloned());
        let keys = &self.config.keybinds;
        for (binding, name) in [
            (&keys.keybinds.new_tab, "new tab"),
            (&keys.keybinds.detach, "detach"),
            (&keys.keybinds.help, "all other shortcuts"),
        ] {
            if !binding.bindings.is_empty() {
                lines.push(entry(binding, name));
            }
        }
        self.overlay = Some(ClientShellOverlay::HomerowMenu(Menu {
            title: format!("Press {}, then:", keys.primary_prefix_label()),
            lines,
            index: 0,
            links: None,
        }));
    }

    pub(in crate::client::shell) fn homerow_menu_key(
        &mut self,
        key: &TerminalKey,
        outcome: &mut ClientShellInput,
    ) {
        let Some(ClientShellOverlay::HomerowMenu(menu)) = &mut self.overlay else {
            return;
        };
        match key.code {
            KeyCode::Down | KeyCode::Char('j' | 'ｊ') => {
                menu.index = (menu.index + 1).min(menu.lines.len().saturating_sub(1));
            }
            KeyCode::Up | KeyCode::Char('k' | 'ｋ') => {
                menu.index = menu.index.saturating_sub(1);
            }
            _ if menu.links.is_some() => self.follow_homerow_link(key, outcome),
            _ => self.overlay = None,
        }
        outcome.repaint = true;
    }

    pub(in crate::client::shell) fn render_homerow_menu(
        &self,
        buffer: &mut Buffer,
        area: Rect,
        menu: &Menu,
    ) {
        if area.is_empty() {
            return;
        }
        Clear.render(area, buffer);
        let palette = &self.config.palette;
        let title = Style::default()
            .fg(palette.accent)
            .bg(palette.panel_bg)
            .add_modifier(Modifier::BOLD);
        let body = Style::default().fg(palette.text);
        render::put_text(buffer, area.x, area.y, area.width, &menu.title, title);
        let height = usize::from(area.height.saturating_sub(2));
        let links = menu.links.is_some();
        let offset = if links {
            menu.index.saturating_sub(height / 2)
        } else {
            menu.index
        };
        let first = offset.min(menu.lines.len().saturating_sub(height));
        for (i, line) in menu.lines.iter().skip(first).take(height).enumerate() {
            let label;
            let line = if links {
                let key = links::KEYS.chars().nth(first + i).unwrap_or(' ');
                label = format!("[{key}] {line}");
                &label
            } else {
                line
            };
            render::put_text(
                buffer,
                area.x,
                area.y + 1 + i as u16,
                area.width,
                line,
                if links && first + i == menu.index {
                    title
                } else {
                    body
                },
            );
        }
        if area.height > 1 {
            render::put_text(
                buffer,
                area.x,
                area.bottom() - 1,
                area.width,
                if links {
                    "enter open · tab remote files · esc close"
                } else {
                    "j/k scroll · esc close"
                },
                title,
            );
        }
    }
}
