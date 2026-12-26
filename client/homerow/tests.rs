use super::*;

fn homerow_state() -> (ClientShellState, ClientEndpointId) {
    let (mut state, remote) = state_with_scrollable_agents();
    let config: Config = toml::from_str(
        r#"
        [keys]
        switch_tab = "prefix+alt+1..9"
        next_workspace = "prefix+alt+j"
        previous_workspace = "prefix+alt+k"
        focus_pane_left = "prefix+alt+h"
        focus_pane_right = "prefix+alt+l"
        [experimental]
        switch_ascii_input_source_in_prefix = true
        [ui.sidebar.agents]
        rows = [["state_icon", {token = "$homerow"}, "machine", "workspace"], ["agent"]]
        [[keys.command]]
        key = "prefix+,"
        type = "plugin_action"
        command = "sodeyama.reach.say"
        [[keys.command]]
        key = "prefix+."
        type = "plugin_action"
        command = "sodeyama.reach.open"
        [[keys.command]]
        key = ["prefix+1", "prefix+１"]
        type = "plugin_action"
        command = "sodeyama.homerow.agent-1"
        [[keys.command]]
        key = ["prefix+9", "prefix+９"]
        type = "plugin_action"
        command = "sodeyama.homerow.agent-9"
        [[keys.command]]
        key = ["prefix+a", "prefix+ａ"]
        type = "plugin_action"
        command = "sodeyama.homerow.agent-10"
        [[keys.command]]
        key = "prefix+space"
        type = "plugin_action"
        command = "sodeyama.homerow.next-waiting"
        [[keys.command]]
        key = ["prefix+j", "prefix+ｊ"]
        type = "popup"
        command = "exec python3 /tmp/sodeyama.homerow/homerow.py move next-agent"
        [[keys.command]]
        key = ["prefix+k", "prefix+ｋ"]
        type = "popup"
        command = "exec python3 /tmp/sodeyama.homerow/homerow.py move previous-agent"
        [[keys.command]]
        key = ["prefix+l", "prefix+ｌ"]
        type = "popup"
        command = "exec python3 /tmp/sodeyama.homerow/homerow.py move next-tab"
        [[keys.command]]
        key = ["prefix+h", "prefix+ｈ"]
        type = "popup"
        command = "exec python3 /tmp/sodeyama.homerow/homerow.py move previous-tab"
    "#,
    )
    .unwrap();
    assert!(config.collect_diagnostics().is_empty());
    state.config = ClientShellConfig::from_config(&config);
    state.agent_scroll = 0;
    (state, remote)
}

fn keys(state: &mut ClientShellState, input: &str) -> ClientShellInput {
    let events = input.chars().map(|c| {
        let (code, modifiers) = match c {
            '\x02' => (KeyCode::Char('b'), KeyModifiers::CONTROL),
            '\x1b' => (KeyCode::Esc, KeyModifiers::NONE),
            '\r' => (KeyCode::Enter, KeyModifiers::NONE),
            _ => (KeyCode::Char(c), KeyModifiers::NONE),
        };
        RawInputEvent::Key(crate::input::TerminalKey::new(code, modifiers))
    });
    state.handle_raw_events(events.collect())
}

fn label(state: &mut ClientShellState, endpoint: &ClientEndpointId, pane: &str) -> String {
    let buffer = state.compose(120, 80).unwrap().to_ratatui_buffer().unwrap();
    let (rect, _, _) = state
        .hits
        .endpoint_agents
        .iter()
        .find(|(_, e, p)| e == endpoint && p == pane)
        .unwrap();
    (rect.x..rect.right())
        .map(|x| buffer[(x, rect.y)].symbol())
        .collect()
}

#[test]
fn homerow_labels_and_jumps_include_remote_but_not_stale_agents() {
    let (mut state, remote) = homerow_state();
    assert!(label(&mut state, &ClientEndpointId::Local, "pane_1").contains("[1]"));
    assert!(label(&mut state, &remote, "pane_1").contains("[9]"));
    assert!(label(&mut state, &remote, "pane_2").contains("[a]"));
    for input in ["\x02a", "\x02ａ"] {
        let result = keys(&mut state, input);
        assert!(matches!(result.actions.as_slice(),
            [ClientShellAction::ActivateEndpoint { endpoint_id, target: Some(ClientEndpointFocusTarget::Pane(pane)) }]
            if endpoint_id == &remote && pane == "pane_2"));
    }
    state.set_endpoint_status(&remote, ClientEndpointStatus::Reconnecting);
    assert!(!label(&mut state, &remote, "pane_2").contains("[a]"));
    assert!(keys(&mut state, "\x02a").actions.is_empty());
    assert!(state.activate_endpoint_projection(&ClientEndpointId::Local));
    state.set_endpoint_status(&remote, ClientEndpointStatus::Online);
    assert!(label(&mut state, &remote, "pane_2").contains("[a]"));
}

#[test]
fn homerow_fast_move_waits_for_confirmation_and_holds_ascii_until_then() {
    let (mut state, remote) = homerow_state();
    let result = keys(&mut state, "\x02ｋk");
    assert!(result.actions.is_empty() && result.requests.is_empty());
    assert_eq!(state.take_input_source_changes(), vec![true]);
    assert_eq!(state.active_endpoint_id, ClientEndpointId::Local);
    assert!(label(&mut state, &remote, "pane_7").contains("▶"));
    let result = keys(&mut state, "ｊ\r");
    assert_eq!(state.take_input_source_changes(), vec![false]);
    assert!(matches!(result.actions.as_slice(),
        [ClientShellAction::ActivateEndpoint { endpoint_id, target: Some(ClientEndpointFocusTarget::Pane(pane)) }]
        if endpoint_id == &remote && pane == "pane_8"));
}

#[test]
fn homerow_cancel_and_endpoint_reboot_cannot_focus_another_pane() {
    let (mut state, remote) = homerow_state();
    for cancel in ["q", "ｑ"] {
        let result = keys(&mut state, &format!("\x02kｋ{cancel}"));
        assert!(result.actions.is_empty() && result.requests.is_empty());
        assert!(state.overlay.is_none());
        assert_eq!(state.agent_scroll, 0);
    }
    keys(&mut state, "\x02k");
    let mut next = state.endpoints[1].snapshot.clone().unwrap();
    next.boot_id = "new".into();
    state.set_endpoint_snapshot(&remote, next);
    let result = keys(&mut state, "\x1b");
    assert!(result.actions.is_empty() && result.requests.is_empty());
    assert!(state.overlay.is_none());
}

#[test]
fn homerow_waiting_prefers_questions_and_skips_current_or_offline() {
    let (mut state, remote) = homerow_state();
    state.endpoints[0].snapshot.as_mut().unwrap().agents[1].agent_status = AgentStatus::Done;
    state.endpoints[1].snapshot.as_mut().unwrap().agents[0].agent_status = AgentStatus::Blocked;
    for key in ["\x02 ", "\x02　"] {
        let result = keys(&mut state, key);
        assert!(matches!(result.actions.as_slice(),
            [ClientShellAction::ActivateEndpoint { endpoint_id, target: Some(ClientEndpointFocusTarget::Pane(pane)) }]
            if endpoint_id == &remote && pane == "pane_1"));
    }
    state.set_endpoint_status(&remote, ClientEndpointStatus::Reconnecting);
    let result = keys(&mut state, "\x02 ");
    assert!(matches!(result.actions.as_slice(),
        [ClientShellAction::ActivateEndpoint { endpoint_id: ClientEndpointId::Local, target: Some(ClientEndpointFocusTarget::Pane(pane)) }]
        if pane == "pane_2"));
    state.endpoints[0].snapshot.as_mut().unwrap().agents[1].agent_status = AgentStatus::Idle;
    state.endpoints[0].snapshot.as_mut().unwrap().agents[0].agent_status = AgentStatus::Blocked;
    assert!(keys(&mut state, "\x02 ").actions.is_empty());
}

#[test]
fn homerow_links_only_open_selected_web_addresses() {
    let (mut state, remote) = homerow_state();
    assert!(state.activate_endpoint_projection(&remote));
    let mut view = surface();
    view.boot_id = "remote-boot".into();
    view.frame.hyperlinks = vec![
        "file:///tmp/test".into(),
        "javascript:alert(1)".into(),
        "https://example.invalid/\x1b[2J".into(),
        "https://example.invalid/ok".into(),
    ];
    for (i, cell) in view.frame.cells.iter_mut().take(4).enumerate() {
        cell.hyperlink = Some(i as u32);
    }
    state.set_pane_surface(view);
    for prefix in ["\x02.", "\x02．", "\x02。"] {
        assert!(keys(&mut state, prefix).actions.is_empty());
        assert_eq!(state.take_input_source_changes(), vec![true]);
        let result = keys(&mut state, "ａ");
        assert!(
            matches!(result.actions.as_slice(), [ClientShellAction::OpenSafeWebUrl(url)]
            if url == "https://example.invalid/ok")
        );
        assert_eq!(state.take_input_source_changes(), vec![false]);
    }
    keys(&mut state, "\x02.");
    let mut next = state.endpoints[1].snapshot.clone().unwrap();
    next.boot_id = "changed".into();
    state.set_endpoint_snapshot(&remote, next);
    assert!(keys(&mut state, "\r").actions.is_empty());
}

#[test]
fn homerow_popup_waits_without_typing_into_the_underlying_pane() {
    let (mut state, remote) = homerow_state();
    assert!(state.activate_endpoint_projection(&remote));
    let result = keys(&mut state, "\x02、a\r");
    assert!(state.popup_pending);
    assert!(result.actions.is_empty() && result.requests.is_empty());
    let mut next = state.endpoints[1].snapshot.clone().unwrap();
    next.boot_id = "changed".into();
    state.set_endpoint_snapshot(&remote, next);
    state.tick_homerow(std::time::Instant::now());
    assert!(!state.popup_pending);
}
