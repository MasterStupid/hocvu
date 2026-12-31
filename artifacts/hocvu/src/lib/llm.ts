import type { LlmModesStatus } from './api';

export const DEFAULT_LOCAL_LLM_SUSPENDED_MSG =
  'LLM Local (Local Qwen) đang tạm ngưng khi chạy trên phiên bản Cloud. Vui lòng sử dụng chế độ API (Cloud) hoặc Trích xuất.';

export function isCloudHost(hostname?: string): boolean {
  const host = (
    hostname ?? (typeof window !== 'undefined' ? window.location.hostname : '')
  ).trim().toLowerCase();
  if (!host) return false;
  if (
    host === 'localhost'
    || host === '127.0.0.1'
    || host === '0.0.0.0'
    || host === '::1'
    || host === '[::1]'
    || host.endsWith('.localhost')
  ) {
    return false;
  }
  return true;
}

export function getLocalQwenSuspension(
  llmModes?: LlmModesStatus | null,
  hostname?: string,
): { suspended: boolean; isCloud: boolean; reason: string } {
  const qwen = llmModes?.modes?.local_qwen;
  const isCloud = Boolean(llmModes?.cloud_mode || isCloudHost(hostname));
  if (qwen?.suspended) {
    return {
      suspended: true,
      isCloud: true,
      reason: qwen.suspension_reason || DEFAULT_LOCAL_LLM_SUSPENDED_MSG,
    };
  }
  if (llmModes && isCloud && !qwen?.ready) {
    return {
      suspended: true,
      isCloud: true,
      reason: DEFAULT_LOCAL_LLM_SUSPENDED_MSG,
    };
  }
  return { suspended: false, isCloud, reason: '' };
}
