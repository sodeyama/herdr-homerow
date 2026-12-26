use super::*;

fn homerow_state() -> (ClientShellState, ClientEndpointId) {
    let (mut state, remote) = state_with_scrollable_agents();
    let config: Config = toml::from_str(
        r#"
        [keys]
        switch_tab = "prefix+alt+1..9"
        [ui.sidebar.agents]
        rows = [["state_icon", {token = "$homerow"}, "machine", "workspace"], ["agent"]]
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
