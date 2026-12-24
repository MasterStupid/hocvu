import { describe, expect, it, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RichText } from '@/components/chat/rich-text';
import { SignIn } from '@/components/admin/sign-in';
import { AdminAuthProvider } from '@/lib/admin-auth';
import { refusalLabel } from '@/lib/format';

vi.mock('@/components/app-shell', () => ({
  useSidebar: () => ({ collapsed: false, setCollapsed: vi.fn(), toggle: vi.fn() }),
}));

describe('QA Report P2 UI fixes', () => {
  it('renders plain https URLs and markdown links inside RichText as safe clickable anchors', () => {
    render(
      <RichText
        text={
          'Nộp hồ sơ tại https://onegate.dhhp.edu.vn/ticket/center/1030, tra cứu [OneGate Search](https://onegate.dhhp.edu.vn/search) hoặc `CTSV03`.'
        }
      />,
    );

    const links = screen.getAllByRole('link');
    expect(links).toHaveLength(2);
    expect(links[0]).toHaveAttribute('href', 'https://onegate.dhhp.edu.vn/ticket/center/1030');
    expect(links[0]).toHaveAttribute('target', '_blank');
    expect(links[0]).toHaveAttribute('rel', 'noopener noreferrer');
    expect(links[1]).toHaveAttribute('href', 'https://onegate.dhhp.edu.vn/search');
    expect(links[1]).toHaveTextContent('OneGate Search');
    expect(screen.getByText('CTSV03').tagName).toBe('CODE');
  });

  it('blocks unsafe javascript: URLs inside RichText', () => {
    render(<RichText text="Không mở [click](javascript:alert(1)) hay javascript:alert(2)" />);
    expect(screen.queryAllByRole('link')).toHaveLength(0);
  });

  it('does not expose default password or HV_API_TOKEN/.env hints on admin SignIn page', () => {
    const qc = new QueryClient();
    const { container } = render(
      <QueryClientProvider client={qc}>
        <AdminAuthProvider>
          <SignIn />
        </AdminAuthProvider>
      </QueryClientProvider>,
    );
    const text = container.textContent || '';
    expect(text).not.toContain('HV_API_TOKEN');
    expect(text).not.toContain('.env');
    expect(text).not.toContain('mật khẩu mặc định');
    expect(screen.getByTestId('input-admin-password')).toBeInTheDocument();
  });

  it('maps English-only refusal reason to friendly Vietnamese message', () => {
    expect(refusalLabel('Unsupported language (Vietnamese only)')).toContain('tiếng Việt');
  });
});
