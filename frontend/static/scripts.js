const CONFIG = {
    queryRoute: "/query",
    fileUploadRoute: "/file/upload",
    fileListRoute: "/file/list",
    fileDeleteRoute: "/file/delete",
};

const queryInput = document.getElementById("query-input");
const queryForm = document.querySelector(".query-form");
const submitQueryBtn = document.getElementById("submit-query");
const resultsBox = document.getElementById("query-results");
const fileInput = document.getElementById("file-input");
const categoryInput = document.getElementById("category-input");
const subjectInput = document.getElementById("subject-input");
const fileList = document.getElementById("file-list");
const submitUploadBtn = document.getElementById("submit-upload-btn");
const selectedFileNameDisplay = document.getElementById("selected-file-name");
let fileListRequest = 0;

queryForm?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const query = queryInput?.value.trim();
    if (!query || !resultsBox || resultsBox.getAttribute("aria-busy") === "true") return;

    showQueryMessage("Searching knowledge base...");
    resultsBox.setAttribute("aria-busy", "true");
    if (submitQueryBtn) submitQueryBtn.disabled = true;

    try {
        const response = await fetch(CONFIG.queryRoute, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ query }),
        });
        if (!response.ok) throw new Error(`Query failed: ${response.status}`);

        const data = await response.json();
        renderQueryResults(data.results);
    } catch (error) {
        showQueryMessage(`Error: ${error instanceof Error ? error.message : "Unknown error"}`, "query-error");
    } finally {
        resultsBox.setAttribute("aria-busy", "false");
        if (submitQueryBtn) submitQueryBtn.disabled = false;
    }
});

function showQueryMessage(message, className = "placeholder-text") {
    const paragraph = document.createElement("p");
    paragraph.className = className;
    paragraph.textContent = message;
    resultsBox.replaceChildren(paragraph);
}

function renderQueryResults(results) {
    if (!Array.isArray(results)) throw new Error("Unexpected query response");
    if (results.length === 0) {
        showQueryMessage("No matching terms found.");
        return;
    }

    const heading = document.createElement("h2");
    heading.className = "results-heading";
    heading.textContent = `${results.length} ${results.length === 1 ? "result" : "results"}`;

    const list = document.createElement("ol");
    list.className = "query-result-list";
    for (const result of results) {
        const item = document.createElement("li");
        item.className = "query-result";

        const term = document.createElement("h3");
        term.textContent = result.term;
        const definition = document.createElement("p");
        definition.className = "query-result-definition";
        definition.textContent = result.definition;
        item.append(term, definition);

        if (result.file_of_origin) {
            const source = document.createElement("p");
            source.className = "query-result-source";
            const filename = result.file_of_origin.split(/[\\/]/).pop();
            source.textContent = `Source: ${filename}`;
            item.appendChild(source);
        }

        list.appendChild(item);
    }
    resultsBox.replaceChildren(heading, list);
}

fileInput?.addEventListener("change", () => {
    const file = fileInput.files?.[0];
    if (selectedFileNameDisplay) {
        selectedFileNameDisplay.textContent = file
            ? `Selected: ${file.name}`
            : "No file selected";
    }
});

submitUploadBtn?.addEventListener("click", async () => {
    const file = fileInput?.files?.[0];
    if (!file || !categoryInput || !subjectInput) return;

    const allowedExtensions = ["csv", "xlsx", "xls"];
    const fileExtension = file.name.split(".").pop()?.toLowerCase();
    if (!fileExtension || !allowedExtensions.includes(fileExtension)) {
        alert("Invalid file type. Please upload a CSV or Excel file.");
        return;
    }

    const category = categoryInput.value.trim();
    const subject = subjectInput.value.trim();
    if (!category || !subject) {
        alert("Both Category and Subject are required before uploading.");
        return;
    }

    const formData = new FormData();
    formData.append("file", file);
    formData.append("category", category);
    formData.append("subject", subject);

    try {
        const response = await fetch(CONFIG.fileUploadRoute, {
            method: "POST",
            body: formData,
        });
        if (!response.ok) throw new Error(`Upload failed: ${response.status}`);

        await refreshFileList();
        fileInput.value = "";
        selectedFileNameDisplay.textContent = "No file selected";
    } catch (error) {
        alert(`Upload error: ${error instanceof Error ? error.message : "Unknown error"}`);
    }
});

function showFileListMessage(message) {
    const item = document.createElement("li");
    item.className = "file-item placeholder";
    item.textContent = message;
    fileList.replaceChildren(item);
}

async function refreshFileList() {
    if (!fileList) return;
    const request = ++fileListRequest;
    try {
        const response = await fetch(CONFIG.fileListRoute, { cache: "no-store" });
        if (!response.ok) throw new Error(`Could not load documents: ${response.status}`);
        const files = await response.json();
        if (request !== fileListRequest) return;
        if (!Array.isArray(files)) throw new Error("Unexpected file list response");
        if (files.length === 0) {
            showFileListMessage("No documents uploaded yet.");
            return;
        }
        fileList.replaceChildren(...files.map(createFileItem));
    } catch (error) {
        if (request === fileListRequest) {
            showFileListMessage(`Unable to load documents. ${error.message}`);
        }
    }
}

function createFileItem(file) {
    const item = document.createElement("li");
    item.className = "file-item";

    const name = document.createElement("span");
    name.textContent = file.filename;
    item.appendChild(name);

    const button = document.createElement("button");
    button.type = "button";
    button.className = "delete-btn";
    button.textContent = "Delete";
    button.addEventListener("click", () => confirmFileDeletion(file, button));
    item.appendChild(button);

    return item;
}

function confirmFileDeletion(file, button) {
    const dialog = document.getElementById("delete-dialog");
    if (dialog.open) return;
    document.getElementById("delete-message").textContent =
        `Are you sure you want to delete ${file.filename} and all its terms?`;
    dialog.returnValue = "cancel";
    dialog.addEventListener("close", async () => {
        if (dialog.returnValue !== "yes") return;
        button.disabled = true;
        try {
            const params = new URLSearchParams({ file_id: file.id });
            const response = await fetch(`${CONFIG.fileDeleteRoute}?${params}`, { method: "DELETE" });
            if (!response.ok) {
                const error = await response.json().catch(() => ({}));
                throw new Error(error.detail || `Deletion failed: ${response.status}`);
            }
            await refreshFileList();
        } catch (error) {
            alert(error.message);
        } finally {
            button.disabled = false;
        }
    }, { once: true });
    dialog.showModal();
}

refreshFileList();
