document.addEventListener('DOMContentLoaded', () => {
    const searchInput = document.getElementById('search-input');
    const sendBtn = document.getElementById('send-btn');
    const chatContainer = document.getElementById('chat-container');
    const suggestionsContainer = document.getElementById('suggestions-container');
    const logoContainer = document.getElementById('logo-container');
    const uploadBtn = document.getElementById('upload-btn');
    const fileInput = document.getElementById('pdf-file-input');
    const uploadStatus = document.getElementById('upload-status');
    const docCountLabel = document.getElementById('doc-count-label');
    const newThreadBtn = document.querySelector('.nav-item.new-thread');

    let uploadedDocCount = 0;

    // Sync doc count from server on page load
    async function fetchDocCount() {
        try {
            const res = await fetch('http://127.0.0.1:5000/api/documents');
            const data = await res.json();
            uploadedDocCount = data.documents.length;
            updateDocCount();
        } catch (e) { /* server not running yet, ignore */ }
    }
    fetchDocCount();

    // ---------------------------------------------------------------
    // Textarea auto-resize
    // ---------------------------------------------------------------
    searchInput.addEventListener('input', function () {
        this.style.height = 'auto';
        this.style.height = this.scrollHeight + 'px';
        if (this.value === '') this.style.height = 'auto';
    });

    // ---------------------------------------------------------------
    // Send message on Enter
    // ---------------------------------------------------------------
    searchInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    });

    sendBtn.addEventListener('click', sendMessage);

    // ---------------------------------------------------------------
    // New Thread Handler
    // ---------------------------------------------------------------
    newThreadBtn.addEventListener('click', (e) => {
        e.preventDefault();
        startNewThread();
    });

    async function startNewThread() {
        // 1. Clear backend store
        try {
            await fetch('http://127.0.0.1:5000/api/clear', { method: 'POST' });
        } catch (e) {
            console.error('Failed to clear backend store:', e);
        }

        // 2. Clear frontend state & Re-sync
        uploadedDocCount = 0;
        await fetchDocCount(); // Force sync from zeroed backend
        updateDocCount();
        hideUploadStatus();

        // 3. Reset UI view
        chatContainer.innerHTML = '';
        chatContainer.style.display = 'none';
        logoContainer.style.display = 'flex';
        suggestionsContainer.style.display = 'flex';
        
        // Clear input
        searchInput.value = '';
        searchInput.style.height = 'auto';
    }

    // ---------------------------------------------------------------
    // Upload button → trigger hidden file input
    // ---------------------------------------------------------------
    uploadBtn.addEventListener('click', () => fileInput.click());

    fileInput.addEventListener('change', () => {
        if (fileInput.files.length > 0) {
            uploadPDF(fileInput.files[0]);
            fileInput.value = ''; // reset so same file can be re-uploaded
        }
    });

    // ---------------------------------------------------------------
    // Drag & drop support
    // ---------------------------------------------------------------
    let dragCounter = 0;

    document.addEventListener('dragenter', (e) => {
        e.preventDefault();
        dragCounter++;
        if (dragCounter === 1) showDragOverlay();
    });

    document.addEventListener('dragleave', (e) => {
        e.preventDefault();
        dragCounter--;
        if (dragCounter === 0) removeDragOverlay();
    });

    document.addEventListener('dragover', (e) => e.preventDefault());

    document.addEventListener('drop', (e) => {
        e.preventDefault();
        dragCounter = 0;
        removeDragOverlay();
        const files = e.dataTransfer.files;
        if (files.length > 0 && files[0].name.toLowerCase().endsWith('.pdf')) {
            uploadPDF(files[0]);
        } else {
            showUploadStatus('error', 'Only PDF files are supported.');
        }
    });

    function showDragOverlay() {
        if (document.querySelector('.drag-overlay')) return;
        const overlay = document.createElement('div');
        overlay.className = 'drag-overlay';
        overlay.innerHTML = '<span><i class="ph ph-file-pdf"></i>  Drop your PDF here</span>';
        document.body.appendChild(overlay);
    }

    function removeDragOverlay() {
        const overlay = document.querySelector('.drag-overlay');
        if (overlay) overlay.remove();
    }

    // ---------------------------------------------------------------
    // Upload PDF to backend
    // ---------------------------------------------------------------
    async function uploadPDF(file) {
        showUploadStatus('uploading', `Uploading "${file.name}"...`);

        const formData = new FormData();
        formData.append('file', file);

        try {
            const response = await fetch('http://127.0.0.1:5000/api/upload', {
                method: 'POST',
                body: formData
            });

            const data = await response.json();

            if (response.ok) {
                uploadedDocCount++;
                updateDocCount();
                showUploadStatus(
                    'success',
                    `"${data.filename}" uploaded — ${data.pages_extracted} pages, ${data.chunks_created} chunks indexed.`
                );
                // Auto-hide after 5 seconds
                setTimeout(() => hideUploadStatus(), 5000);
            } else {
                showUploadStatus('error', data.error || 'Upload failed.');
            }
        } catch (err) {
            console.error('Upload error:', err);
            showUploadStatus('error', 'Could not connect to backend. Is the Flask server running?');
        }
    }

    // ---------------------------------------------------------------
    // Upload status banner helpers
    // ---------------------------------------------------------------
    function showUploadStatus(type, message) {
        uploadStatus.className = 'upload-status ' + type;
        const icons = {
            uploading: '<i class="ph ph-circle-notch spinner"></i>',
            success: '<i class="ph ph-check-circle"></i>',
            error: '<i class="ph ph-warning-circle"></i>'
        };
        uploadStatus.innerHTML = (icons[type] || '') + '<span>' + message + '</span>';
    }

    function hideUploadStatus() {
        uploadStatus.className = 'upload-status hidden';
        uploadStatus.innerHTML = '';
    }

    function updateDocCount() {
        if (uploadedDocCount === 0) {
            docCountLabel.textContent = 'No docs';
            uploadBtn.classList.remove('has-docs');
        } else {
            docCountLabel.textContent = uploadedDocCount + (uploadedDocCount === 1 ? ' doc' : ' docs');
            uploadBtn.classList.add('has-docs');
        }
    }

    // ---------------------------------------------------------------
    // Send chat message
    // ---------------------------------------------------------------
    async function sendMessage() {
        const message = searchInput.value.trim();
        if (!message) return;

        searchInput.value = '';
        searchInput.style.height = 'auto';

        // Switch to chat view
        logoContainer.style.display = 'none';
        suggestionsContainer.style.display = 'none';
        chatContainer.style.display = 'flex';

        appendMessage('user', message);
        const loadingId = addLoadingIndicator();
        scrollToBottom();

        try {
            const response = await fetch('http://127.0.0.1:5000/api/chat', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ message })
            });

            const data = await response.json();
            removeLoadingIndicator(loadingId);

            if (response.ok) {
                appendMessage('ai', data.response, data.sources || []);
            } else {
                appendMessage('ai', 'Sorry, I encountered an error: ' + (data.error || 'Unknown error'));
            }
        } catch (error) {
            console.error('Error connecting to backend:', error);
            removeLoadingIndicator(loadingId);
            appendMessage('ai', 'Failed to connect to the backend. Make sure Flask is running on http://127.0.0.1:5000');
        }

        scrollToBottom();
    }

    // ---------------------------------------------------------------
    // Render messages
    // ---------------------------------------------------------------
    function appendMessage(sender, text, sources) {
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${sender}-message`;

        // Header
        const headerDiv = document.createElement('div');
        headerDiv.className = 'message-header';
        const icon = document.createElement('i');
        const nameSpan = document.createElement('span');

        if (sender === 'user') {
            icon.className = 'ph ph-user';
            nameSpan.textContent = 'You';
        } else {
            icon.className = 'ph ph-sparkle';
            nameSpan.textContent = 'Task AI';
        }

        headerDiv.appendChild(icon);
        headerDiv.appendChild(nameSpan);

        // Content
        const contentDiv = document.createElement('div');
        contentDiv.className = 'message-content';
        contentDiv.textContent = text;

        messageDiv.appendChild(headerDiv);
        messageDiv.appendChild(contentDiv);

        // Source citations (only for AI messages with sources)
        if (sender === 'ai' && sources && sources.length > 0) {
            const sourcesDiv = document.createElement('div');
            sourcesDiv.className = 'message-sources';
            sources.forEach(src => {
                const tag = document.createElement('span');
                tag.className = 'source-tag';
                tag.innerHTML = '<i class="ph ph-file-pdf"></i>' + src;
                sourcesDiv.appendChild(tag);
            });
            messageDiv.appendChild(sourcesDiv);
        }

        chatContainer.appendChild(messageDiv);
    }

    // ---------------------------------------------------------------
    // Loading indicator
    // ---------------------------------------------------------------
    function addLoadingIndicator() {
        const id = 'loading-' + Date.now();
        const messageDiv = document.createElement('div');
        messageDiv.className = 'message ai-message';
        messageDiv.id = id;

        const headerDiv = document.createElement('div');
        headerDiv.className = 'message-header';
        const icon = document.createElement('i');
        icon.className = 'ph ph-sparkle';
        const nameSpan = document.createElement('span');
        nameSpan.textContent = 'Task AI';
        headerDiv.appendChild(icon);
        headerDiv.appendChild(nameSpan);

        const dotsDiv = document.createElement('div');
        dotsDiv.className = 'loading-dots';
        dotsDiv.appendChild(document.createElement('div'));
        dotsDiv.appendChild(document.createElement('div'));
        dotsDiv.appendChild(document.createElement('div'));

        messageDiv.appendChild(headerDiv);
        messageDiv.appendChild(dotsDiv);
        chatContainer.appendChild(messageDiv);

        return id;
    }

    function removeLoadingIndicator(id) {
        const el = document.getElementById(id);
        if (el) el.remove();
    }

    function scrollToBottom() {
        const mainContent = document.querySelector('.main-content');
        if (mainContent) mainContent.scrollTop = mainContent.scrollHeight;
    }
});
