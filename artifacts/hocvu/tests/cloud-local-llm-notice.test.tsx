import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { Composer } from '@/components/chat/composer';
import type { LlmModesStatus } from '@/lib/api';
import { getLocalQwenSuspension, isCloudHost } from '@/lib/llm';

const CLOUD_MODES: LlmModesStatus = {
  default_mode: 'api',
  configured: true,
  active_label: 'API (gemini: gemini-3.1-flash-lite)',
  cloud_mode: true,
  modes: {
    api: {
      label: 'Cách 1 · API (Cloud)',
      configured: true,
      ready: true,
      provider: 'gemini',
      model: 'gemini-3.1-flash-lite',
    },
    local_qwen: {
      label: 'Cách 2 · Local Qwen',
      configured: false,
      ready: false,
      suspended: true,
      suspension_reason: 'LLM Local (Local Qwen) đang tạm ngưng khi chạy trên phiên bản Cloud. Vui lòng sử dụng chế độ API (Cloud) hoặc Trích xuất.',
      engine: 'suspended',
      model: 'Qwen/Qwen2.5-1.5B-Instruct',
      ollama_running: false,
      transformers_installed: false,
      weights_cached: false,
    },
  },
};

describe('Cloud Local LLM suspension notice', () => {
  it('detects cloud hosts vs localhost accurately', () => {
    expect(isCloudHost('hocvu.app')).toBe(true);
    expect(isCloudHost('localhost')).toBe(false);
    expect(isCloudHost('127.0.0.1')).toBe(false);

    const onCloudHost = getLocalQwenSuspension(
      {
        ...CLOUD_MODES,
        cloud_mode: false,
        modes: {
          ...CLOUD_MODES.modes,
          local_qwen: { ...CLOUD_MODES.modes.local_qwen, suspended: false, ready: false },
        },
      },
      'hocvu.app',
    );
    expect(onCloudHost.suspended).toBe(true);
    expect(onCloudHost.reason).toContain('tạm ngưng');

    const onLocalReady = getLocalQwenSuspension(
      {
        ...CLOUD_MODES,
        cloud_mode: false,
        modes: {
          ...CLOUD_MODES.modes,
          local_qwen: { ...CLOUD_MODES.modes.local_qwen, suspended: false, ready: true },
        },
      },
      'localhost',
    );
    expect(onLocalReady.suspended).toBe(false);
  });

  it('shows suspension banner in Composer on cloud and re-opens it on Local Qwen click', async () => {
    const user = userEvent.setup();
    const onLlmMode = vi.fn();
    const onSuspendedClick = vi.fn();

    render(
      <Composer
        value=""
        onChange={vi.fn()}
        onSubmit={vi.fn()}
        canSend
        blockedReason={null}
        refDate=""
        onRefDate={vi.fn()}
        useAi
        onUseAi={vi.fn()}
        llmMode="api"
        onLlmMode={onLlmMode}
        llmModes={CLOUD_MODES}
        onLocalLlmSuspendedClick={onSuspendedClick}
      />,
    );

    const banner = screen.getByTestId('banner-local-llm-suspended');
    expect(banner).toHaveTextContent(/Tạm ngưng LLM Local/i);
    expect(screen.getByTestId('button-llm-mode-local_qwen')).toHaveTextContent(/Tạm ngưng/i);

    await user.click(screen.getByTestId('button-dismiss-local-suspended'));
    expect(screen.queryByTestId('banner-local-llm-suspended')).not.toBeInTheDocument();

    await user.click(screen.getByTestId('button-llm-mode-local_qwen'));
    expect(onLlmMode).not.toHaveBeenCalled();
    expect(onSuspendedClick).toHaveBeenCalledTimes(1);
    expect(screen.getByTestId('banner-local-llm-suspended')).toBeInTheDocument();
  });
});
