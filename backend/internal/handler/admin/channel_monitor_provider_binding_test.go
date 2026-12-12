//go:build unit

package admin

import (
	"fmt"
	"testing"

	"github.com/gin-gonic/gin/binding"
	"github.com/stretchr/testify/require"
)

func TestChannelMonitorProviderBindingKeepsRunningHubAndOllamaCloud(t *testing.T) {
	providers := []struct {
		provider string
		modes    []string
	}{
		{"runninghub", []string{"runninghub_llm", "runninghub_ai_app", "runninghub_workflow", "runninghub_comfyui"}},
		{"ollama_cloud", []string{"chat_completions"}},
	}
	for _, tc := range providers {
		for _, mode := range tc.modes {
			t.Run(tc.provider+"/"+mode, func(t *testing.T) {
				body := fmt.Appendf(nil, `{"name":"monitor","provider":%q,"api_mode":%q,"interval_seconds":60}`, tc.provider, mode)
				require.NoError(t, binding.JSON.BindBody(body, &channelMonitorCreateRequest{}))
				require.NoError(t, binding.JSON.BindBody(body, &channelMonitorUpdateRequest{}))
				require.NoError(t, binding.JSON.BindBody(body, &channelMonitorTemplateCreateRequest{}))
				require.NoError(t, binding.JSON.BindBody(body, &channelMonitorTemplateUpdateRequest{}))
			})
		}
	}
}
