(() => {
  'use strict';
  const $ = (key) => document.querySelector(`[data-doc="${key}"]`);
  const dom = { form: $('upload-form'), input: $('file-input'), ocr: $('ocr'), queue: $('queue'), selected: $('selected-file'), status: $('status'), table: $('table'), count: $('count'), reindex: $('reindex'), zone: $('drop-zone'), upload: $('upload'), removeQueued: $('remove-queued'), removeLibrary: $('remove-library'), preview: $('preview'), previewTitle: $('preview-title'), previewMeta: $('preview-meta'), previewText: $('preview-text'), closePreview: $('close-preview') };
  let queue = [], librarySelection = new Set(), uploading = false;
  dom.backup = $('backup'); dom.backupDownload = $('backup-download'); dom.storageStatus = $('storage-status');
  const MAX_BATCH_FILES = 20, MAX_BATCH_BYTES = 50 * 1024 * 1024;
  const escapeHTML = (value) => String(value ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  let runtimeAdminToken = '';
  const formatSize = (bytes) => bytes < 1024 * 1024 ? `${Math.ceil(bytes / 1024)} KB` : `${(bytes / 1024 / 1024).toFixed(1)} MB`;
  const setStatus = (message, type = '') => { dom.status.textContent = message; dom.status.className = `upload-status ${type}`; };
  const today = () => new Date().toISOString().slice(0, 10);
  async function request(url, options = {}) {
    const callFetch = (tok) => fetch(url, tok ? { ...options, headers: { ...(options.headers || {}), 'X-HocVu-Token': tok } } : options);
    let response = await callFetch(runtimeAdminToken);
    if (response && response.status === 401 && typeof window !== 'undefined' && typeof window.prompt === 'function') {
      const entered = window.prompt('Nhập mật khẩu quản trị (HV_API_TOKEN) để truy cập Quản lý tài liệu:');
      if (entered && entered.trim()) {
        runtimeAdminToken = entered.trim();
        response = await callFetch(runtimeAdminToken);
      }
    }
    return HocVuAPI.readResponse(response, 'Không thể hoàn tất yêu cầu.');
  }
  const dateEditor = HocVuDocumentDates.createDateEditor({
    dialog: $('date-dialog'), form: $('date-form'), input: $('date-input'),
    name: $('date-name'), status: $('date-status'), cancel: $('date-cancel'), save: $('date-save'),
    request,
    onSaved: async () => {
      await load();
      setStatus('Đã sửa ngày áp dụng và cập nhật chỉ mục tìm kiếm.', 'success');
    },
  });
  function updateSelected() {
    dom.selected.textContent = queue.length ? `${queue.length} tệp trong hàng đợi` : 'Chưa chọn tệp';
    dom.upload.disabled = uploading || !queue.length;
    dom.removeQueued.disabled = uploading || !queue.some((item) => item.selected);
    dom.removeLibrary.disabled = uploading || !librarySelection.size;
    dom.reindex.disabled = uploading;
    dom.backup.disabled = uploading;
    dom.queue.querySelectorAll('input').forEach((input) => { input.disabled = uploading; });
    dom.table.querySelectorAll('[data-delete], [data-library-select], [data-edit-date]').forEach((input) => { input.disabled = uploading; });
  }
  function renderQueue() {
    dom.queue.innerHTML = queue.length ? `<h3>Hàng đợi tải lên</h3>${queue.map((item) => `<article class="queue-item"><label><input data-queue-select="${escapeHTML(item.id)}" type="checkbox" ${item.selected ? 'checked' : ''}> Chọn</label><strong>${escapeHTML(item.file.name)}</strong><small>${formatSize(item.file.size)}</small><div class="queue-fields"><label>STT<input data-queue-field="order" data-queue-id="${escapeHTML(item.id)}" type="number" min="1" value="${escapeHTML(item.order)}"></label><label>Số quyết định<input data-queue-field="decision_number" data-queue-id="${escapeHTML(item.id)}" value="${escapeHTML(item.decision_number)}"></label><label>Điều / khoản<input data-queue-field="article_clause" data-queue-id="${escapeHTML(item.id)}" value="${escapeHTML(item.article_clause)}"></label><label>Ngày áp dụng<input data-queue-field="document_date" data-queue-id="${escapeHTML(item.id)}" type="date" value="${escapeHTML(item.document_date)}"></label><label class="queue-ocr"><input data-queue-field="ocr" data-queue-id="${escapeHTML(item.id)}" type="checkbox" ${item.ocr ? 'checked' : ''}> OCR</label></div></article>`).join('')}` : '';
    dom.queue.querySelectorAll('[data-queue-select]').forEach((input) => input.addEventListener('change', () => { queue.find((entry) => entry.id === input.dataset.queueSelect).selected = input.checked; updateSelected(); }));
    dom.queue.querySelectorAll('[data-queue-field]').forEach((input) => input.addEventListener('change', () => { const item = queue.find((entry) => entry.id === input.dataset.queueId); item[input.dataset.queueField] = input.type === 'checkbox' ? input.checked : input.value; }));
    updateSelected();
  }
  function addFiles(files) { for (const file of files) { if (!/\.(pdf|docx|png|jpe?g|webp)$/i.test(file.name) || !file.size || file.size > 25 * 1024 * 1024) { setStatus(`${file.name}: chỉ nhận PDF/DOCX/PNG/JPG/WEBP, từ 1 byte đến 25 MB.`, 'error'); continue; } if (queue.length >= MAX_BATCH_FILES || queue.reduce((sum, item) => sum + item.file.size, 0) + file.size > MAX_BATCH_BYTES) { setStatus('Hàng đợi tối đa 20 tệp, tổng 50 MB. Hãy xử lý hàng đợi trước khi thêm tệp.', 'error'); break; } const isImg = /\.(png|jpe?g|webp)$/i.test(file.name); queue.push({ id: `${Date.now()}-${Math.random()}`, file, selected: false, order: String(queue.length + 1), decision_number: '', article_clause: '', document_date: today(), ocr: isImg ? true : dom.ocr.checked }); } dom.input.value = ''; renderQueue(); }
  function metadataLine(item) { return [item.order && `STT ${item.order}`, item.decision_number && `QĐ ${item.decision_number}`, item.article_clause, item.document_date, item.ocr && 'OCR'].filter(Boolean).join(' · '); }
  async function load() {
    const items = await request('/api/documents'), uploads = items.filter((item) => item.kind === 'uploaded');
    dom.count.textContent = `${uploads.length} tài liệu tải lên · ${items.length} nguồn đã lập chỉ mục`;
    dom.table.innerHTML = items.map((item) => { const eid = escapeHTML(item.id); return `<tr><td>${item.kind === 'uploaded' ? `<input data-library-select="${eid}" type="checkbox" ${librarySelection.has(item.id) ? 'checked' : ''}>` : ''}</td><td><strong>${escapeHTML(item.title)}</strong><small>${escapeHTML(item.filename || item.rid)}${item.size ? ` · ${formatSize(item.size)}` : ' · Dữ liệu minh họa'} · ${item.chunk_count || 0} đoạn truy xuất${metadataLine(item) ? `<br>${escapeHTML(metadataLine(item))}` : ''}</small></td><td>${escapeHTML(item.format || 'DATA')}</td><td><span class="status-tag ${item.status === 'ready' ? 'ready' : 'demo'}">${item.kind === 'uploaded' ? (item.ocr ? 'Đã OCR & chuẩn hóa' : 'Đã chuẩn hóa') : 'Minh họa'}</span></td><td>${item.uploaded_at ? new Date(item.uploaded_at).toLocaleString('vi-VN') : escapeHTML(item.valid_from || '')}</td><td>${item.kind === 'uploaded' ? `<button class="date-edit-button" data-edit-date="${eid}" type="button">Sửa ngày áp dụng</button> <button class="delete-button" data-preview="${eid}" type="button">Xem nội dung</button> <button class="delete-button" data-delete="${eid}" type="button">Xóa</button>` : ''}</td></tr>`; }).join('') || '<tr><td colspan="6">Chưa có tài liệu.</td></tr>';
    dom.table.querySelectorAll('[data-library-select]').forEach((input) => input.addEventListener('change', () => { input.checked ? librarySelection.add(input.dataset.librarySelect) : librarySelection.delete(input.dataset.librarySelect); dom.removeLibrary.disabled = !librarySelection.size; }));
    dom.table.querySelectorAll('[data-delete]').forEach((button) => button.addEventListener('click', () => deleteDocuments([button.dataset.delete])));
    dom.table.querySelectorAll('[data-preview]').forEach((button) => button.addEventListener('click', () => preview(button.dataset.preview)));
    dom.table.querySelectorAll('[data-edit-date]').forEach((button) => button.addEventListener('click', () => {
      const item = uploads.find((entry) => entry.id === button.dataset.editDate);
      if (item) dateEditor.open(item);
    }));
    const available = new Set(uploads.map((item) => item.id));
    librarySelection = new Set([...librarySelection].filter((id) => available.has(id)));
    updateSelected();
  }
  function mutationError(error) {
    // A lost response is not proof of rollback: the server may have committed.
    return error.status ? error.message : `${error.message} Chưa xác nhận được kết quả; máy chủ có thể đã hoàn tất. Hãy tải lại thư viện trước khi thử lại.`;
  }
  async function refreshAfterCommit(message) {
    setStatus(message, 'success');
    try { await load(); }
    catch (error) { setStatus(`${message} Chưa tải lại được thư viện: ${error.message}`, 'success'); }
  }
  async function deleteDocuments(ids) {
    if (uploading || !ids.length) return;
    if (ids.length > MAX_BATCH_FILES) { setStatus('Mỗi lần chỉ xóa tối đa 20 tài liệu.', 'error'); return; }
    if (!confirm(`Xóa ${ids.length} tài liệu đã chọn khỏi cơ sở tri thức? Cả lô sẽ được giữ nguyên nếu cập nhật chỉ mục thất bại.`)) return;
    uploading = true; updateSelected();
    setStatus(`Đang xóa ${ids.length} tài liệu và cập nhật chỉ mục một lần...`);
    try {
      const result = await request('/api/documents/delete-batch', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ids }),
      });
      result.deleted.forEach((id) => librarySelection.delete(id));
      const warning = result.cleanup_pending?.length ? ' Một số tệp gốc chưa dọn được trên đĩa.' : '';
      await refreshAfterCommit(`Đã xóa ${result.deleted.length} tài liệu và cập nhật chỉ mục.${warning}`);
    } catch (error) { setStatus(mutationError(error), 'error'); }
    finally { uploading = false; updateSelected(); }
  }
  async function preview(id) { try { const data = await request(`/api/documents/${encodeURIComponent(id)}/text`); dom.previewTitle.textContent = data.title; dom.previewMeta.textContent = `${data.chunk_count || 0} đoạn truy xuất · văn bản đã trích xuất`; dom.previewText.textContent = data.text; dom.preview.hidden = false; dom.preview.scrollIntoView({ behavior: 'smooth', block: 'start' }); } catch (error) { setStatus(error.message, 'error'); } }
  dom.input.addEventListener('change', () => addFiles([...dom.input.files]));
  ['dragenter', 'dragover'].forEach((event) => dom.zone.addEventListener(event, (e) => { e.preventDefault(); dom.zone.classList.add('dragging'); }));
  ['dragleave', 'drop'].forEach((event) => dom.zone.addEventListener(event, (e) => { e.preventDefault(); dom.zone.classList.remove('dragging'); }));
  dom.zone.addEventListener('drop', (event) => addFiles([...event.dataTransfer.files]));
  dom.removeQueued.addEventListener('click', () => { if (uploading) return; queue = queue.filter((item) => !item.selected); renderQueue(); });
  dom.removeLibrary.addEventListener('click', () => deleteDocuments([...librarySelection]));
  dom.closePreview.addEventListener('click', () => { dom.preview.hidden = true; });
  dom.form.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (uploading || !queue.length) return;
    const batch = queue.map((item) => ({ ...item })), total = batch.length;
    uploading = true; updateSelected();
    try {
      setStatus(`Đang xử lý cả lô ${total} tệp và lập chỉ mục một lần...`);
      const body = new FormData();
      batch.forEach((item) => body.append('files', item.file));
      body.append('metadata', JSON.stringify(batch.map((item) => ({
        ocr: item.ocr, order: item.order, decision_number: item.decision_number,
        article_clause: item.article_clause, document_date: item.document_date,
      }))));
      const result = await request('/api/documents/upload-batch', { method: 'POST', body });
      const completed = new Set(batch.map((item) => item.id));
      queue = queue.filter((item) => !completed.has(item.id));
      renderQueue();
      await refreshAfterCommit(`Đã tải lên và lập chỉ mục ${result.items.length} tài liệu.`);
    } catch (error) {
      setStatus(`${mutationError(error)} Hàng đợi được giữ lại.`, 'error');
    } finally {
      uploading = false; updateSelected();
    }
  });
  dom.reindex.addEventListener('click', async () => { if (uploading) return; uploading = true; updateSelected(); setStatus('Đang xây dựng lại chỉ mục...'); try { const result = await request('/api/documents/reindex', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' }); await refreshAfterCommit(`Đã lập chỉ mục ${result.documents} tài liệu với ${result.chunks} đoạn nội dung.`); } catch (error) { setStatus(mutationError(error), 'error'); } finally { uploading = false; updateSelected(); } });
  dom.backup.addEventListener('click', async () => {
    if (uploading || !confirm('Bản sao lưu bao gồm tài liệu và toàn bộ lịch sử hội thoại, chỉ dành cho quản trị. Tiếp tục?')) return;
    uploading = true; updateSelected(); dom.backupDownload.hidden = true;
    setStatus('Đang tạo và kiểm tra bản sao lưu riêng tư…');
    try {
      const result = await request('/api/admin/storage/backup', { method: 'POST' });
      dom.backupDownload.href = `/api/admin/storage/backups/${encodeURIComponent(result.filename)}`;
      dom.backupDownload.hidden = false;
      setStatus(result.persistent_copy
        ? 'Đã sao lưu riêng tư trên App Storage. Có thể tải thêm một bản về máy.'
        : 'Đã tạo bản sao lưu cục bộ. Hãy tải về máy; bản này chưa được lưu bền vững trên App Storage.', result.persistent_copy ? 'success' : 'warning');
    } catch (error) { setStatus(error.message, 'error'); }
    finally { uploading = false; updateSelected(); }
  });
  request('/api/admin/storage').then((info) => {
    dom.storageStatus.textContent = info.persistent
      ? 'Lưu bền vững: App Storage + PostgreSQL. Chỉ mục cục bộ có thể tự dựng lại.'
      : 'Cảnh báo: đang lưu cục bộ. Phải chuyển dữ liệu trước khi publish.';
  }).catch(() => { dom.storageStatus.textContent = 'Chưa xác minh được nơi lưu dữ liệu. Không publish trước khi kiểm tra.'; });
  renderQueue(); load().catch((error) => setStatus(error.message, 'error'));
})();
