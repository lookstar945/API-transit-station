-- On a fresh install, 251_runninghub_monitor_provider runs after upstream 243
-- and restores its older provider list. On existing installs, 251 is already
-- recorded. Reconcile both install paths without rewriting a shipped migration.
ALTER TABLE channel_monitors
    DROP CONSTRAINT IF EXISTS channel_monitors_provider_check,
    ADD CONSTRAINT channel_monitors_provider_check
    CHECK (provider IN ('openai', 'anthropic', 'gemini', 'grok', 'antigravity',
                       'kimi', 'zhipu', 'deepseek', 'minimax', 'opencode_go',
                       'ollama_cloud', 'runninghub'));

ALTER TABLE channel_monitor_request_templates
    DROP CONSTRAINT IF EXISTS channel_monitor_request_templates_provider_check,
    ADD CONSTRAINT channel_monitor_request_templates_provider_check
    CHECK (provider IN ('openai', 'anthropic', 'gemini', 'grok', 'antigravity',
                       'kimi', 'zhipu', 'deepseek', 'minimax', 'opencode_go',
                       'ollama_cloud', 'runninghub'));

ALTER TABLE channel_monitors
    DROP CONSTRAINT IF EXISTS channel_monitors_api_mode_check,
    ADD CONSTRAINT channel_monitors_api_mode_check
    CHECK (api_mode IN ('chat_completions', 'responses', 'runninghub_llm',
                       'runninghub_ai_app', 'runninghub_workflow', 'runninghub_comfyui'));

ALTER TABLE channel_monitor_request_templates
    DROP CONSTRAINT IF EXISTS channel_monitor_request_templates_api_mode_check,
    ADD CONSTRAINT channel_monitor_request_templates_api_mode_check
    CHECK (api_mode IN ('chat_completions', 'responses', 'runninghub_llm',
                       'runninghub_ai_app', 'runninghub_workflow', 'runninghub_comfyui'));
