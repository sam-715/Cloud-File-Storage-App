const backendBase = window.__BACKEND_BASE_URL__ || ((window.location.hostname === "localhost" || window.location.hostname === "127.0.0.1") ? "http://localhost:5000" : "");
const passwordHelpDefaultMessage = "Your password must be 8-20 characters long, contain letters and numbers, and must not contain spaces or emoji.";
const uploadHelpDefaultMessage = "You can only upload files after you have entered or created a valid password. After you enter a valid password the file input will be enabled and you can select multiple files to upload at once.";
let isUploading = false;

function setMessageState(element, variant, message) {
  const iconId = variant === "success" ? "check-circle-fill" : variant === "warning" ? "exclamation-triangle-fill" : "exclamation-triangle-fill";
  const iconLabel = variant === "success" ? "Success:" : variant === "warning" ? "Warning:" : "Danger:";
  element.className = variant ? `alert alert-${variant} d-flex align-items-center` : "form-text";
  if (variant) {
    element.setAttribute("role", "alert");
    element.innerHTML = `<svg class="app-icon flex-shrink-0 me-2" role="img" aria-label="${iconLabel}"><use href="#${iconId}"/></svg><div>${message}</div>`;
  } else {
    element.removeAttribute("role");
    element.textContent = message;
  }
}

function setUploadAlert(message, variant) {
  const uploadMessage = document.getElementById("formUploadHelpBlock");
  const iconId = variant === "success" ? "check-circle-fill" : variant === "warning" ? "exclamation-triangle-fill" : "exclamation-triangle-fill";
  const iconLabel = variant === "success" ? "Success:" : variant === "warning" ? "Warning:" : "Danger:";
  uploadMessage.className = `alert alert-${variant} d-flex align-items-center`;
  uploadMessage.setAttribute("role", "alert");
  uploadMessage.removeAttribute("aria-label");
  uploadMessage.removeAttribute("aria-valuemin");
  uploadMessage.removeAttribute("aria-valuemax");
  uploadMessage.removeAttribute("aria-valuenow");
  uploadMessage.innerHTML = `<svg class="app-icon flex-shrink-0 me-2" role="img" aria-label="${iconLabel}"><use href="#${iconId}"/></svg><div>${message}</div>`;
}

function setUploadAccess(isAuthenticated) {
  const fileInput = document.getElementById("formFileMultiple");
  const uploadBtn = document.getElementById("uploadBtn");

  document.getElementById("inputPassword2").disabled = isAuthenticated;
  document.getElementById("passwordBtn").disabled = isAuthenticated;
  fileInput.disabled = !isAuthenticated;
  uploadBtn.disabled = !isAuthenticated || fileInput.files.length === 0;
  document.getElementById("logoutBtn").disabled = !isAuthenticated;
}

function resetAuthUi(message = passwordHelpDefaultMessage) {
  const passwordMessage = document.getElementById("passwordHelpBlock");
  const uploadMessage = document.getElementById("formUploadHelpBlock");
  const passwordInput = document.getElementById("inputPassword2");
  const viewPasswordInput = document.getElementById("inputPassword3");
  const fileInput = document.getElementById("formFileMultiple");
  const filesList = document.getElementById("filesList");
  const fileContainer = document.getElementById("fileContainer");

  passwordInput.disabled = false;
  passwordInput.value = "";
  viewPasswordInput.value = "";
  fileInput.value = "";

  setMessageState(passwordMessage, null, message);
  uploadMessage.className = "form-text";
  uploadMessage.removeAttribute("role");
  uploadMessage.removeAttribute("aria-label");
  uploadMessage.removeAttribute("aria-valuemin");
  uploadMessage.removeAttribute("aria-valuemax");
  uploadMessage.removeAttribute("aria-valuenow");
  uploadMessage.textContent = uploadHelpDefaultMessage;

  filesList.innerHTML = "";
  fileContainer.innerHTML = "";
  fileContainer.hidden = true;

  setUploadAccess(false);
}

async function logout() {
  const response = await fetch(`${backendBase}/logout`, {
    method: "POST",
    credentials: "include"
  });

  return response.json();
}

async function authenticatePassword(password, createIfMissing = true) {
  const formData = new FormData();
  formData.append("password", password);
  const endpoint = createIfMissing ? "/password" : "/password/login";

  const response = await fetch(`${backendBase}${endpoint}`, {
    method: "POST",
    body: formData,
    credentials: "include"
  });

  const data = await response.json();
  return { response, data };
}

async function checkHealth() {
  const statusEl = document.getElementById("health");
  const status = document.querySelector(".health-status");
  try {
    const res = await fetch(`${backendBase}/health`);
    const data = await res.json();
    statusEl.textContent = `${data.status} (${data.service})`;
    status.innerHTML = data.status === "online"
      ? '<svg class="app-icon status-icon status-online" role="img" aria-label="Backend online"><use href="#check-circle-fill"/></svg>'
      : '<svg class="app-icon status-icon status-offline" role="img" aria-label="Backend offline"><use href="#exclamation-triangle-fill"/></svg>';
  } catch (error) {
    statusEl.textContent = "Backend offline";
    status.innerHTML = '<svg class="app-icon status-icon status-offline" role="img" aria-label="Backend offline"><use href="#exclamation-triangle-fill"/></svg>';
  }
}

document.getElementById("passwordForm").addEventListener("submit", function(e) {
  e.preventDefault();
  const passwordMessage = document.getElementById("passwordHelpBlock");
  const passwordInput = document.getElementById("inputPassword2");
  const password = passwordInput.value.trim();
  if (password) {
    authenticatePassword(password)
      .then(({ data }) => {
        if (data.code === 200) {
          setMessageState(passwordMessage, "success", data.message || "Welcome back! You can now upload your files.");
          setUploadAccess(true);
        } else if (data.code === 201) {
          setMessageState(passwordMessage, "success", data.message || "Password successfully created! You can now upload your files.");
          setUploadAccess(true);
        } else if (data.code === 400) {
          setMessageState(passwordMessage, "danger", data.message || "Invalid password. Please try again.");
        } else {
          setMessageState(passwordMessage, "danger", data.message || "An error occurred. Please try again.");
        }
      }).catch(error => {
        setMessageState(passwordMessage, "danger", "An error occurred. Please try again.");
      });
  } else {
    setMessageState(passwordMessage, "danger", "Password cannot be empty.");
  }
});

document.getElementById("logoutBtn").addEventListener("click", function() {
  logout()
    .then((data) => {
      resetAuthUi(data.message || "You have been logged out.");
    })
    .catch(() => {
      resetAuthUi("You have been logged out.");
    });
});

document.getElementById("formFileMultiple").addEventListener("change", function(e) {
  const fileInput = e.target;
  const uploadBtn = document.getElementById("uploadBtn");
  uploadBtn.disabled = fileInput.disabled || fileInput.files.length === 0;
});

document.getElementById("uploadForm").addEventListener("submit", function(e) {
  e.preventDefault();
  const uploadMessage = document.getElementById("formUploadHelpBlock");
  const fileInput = document.getElementById("formFileMultiple");
  const uploadBtn = document.getElementById("uploadBtn");
  const files = fileInput.files;

  if (isUploading) {
    return;
  }

  if (files.length > 0) {
    isUploading = true;
    uploadBtn.disabled = true;

    const formData = new FormData();
    for (let i = 0; i < files.length; i++) {
      formData.append("file", files[i]);
    }

    const xhr = new XMLHttpRequest();
    xhr.upload.addEventListener("progress", function(e) {
      if (e.lengthComputable) {
        const percentComplete = Math.round((e.loaded / e.total) * 100);
        uploadMessage.classList.remove("form-text");
        uploadMessage.classList.add("progress");
        uploadMessage.role = "progressbar";
        uploadMessage.ariaLabel = "File upload progress";
        uploadMessage.ariaValueMin = "0";
        uploadMessage.ariaValueMax = "100";
        uploadMessage.ariaValueNow = percentComplete;
        uploadMessage.innerHTML = `<div class="progress-bar text-bg-primary" style="width: ${percentComplete}%">${percentComplete}%</div>`;
      }
    });

    xhr.addEventListener("load", function() {
      let responseData = null;
      try {
        responseData = JSON.parse(xhr.responseText);
      } catch (error) {
        responseData = null;
      }

      if (xhr.status === 200) {
        uploadMessage.classList.remove("progress");
        setUploadAlert(responseData?.message || "Upload complete!", "success");
        fileInput.value = "";
        uploadBtn.disabled = true;
      } else if (xhr.status === 401) {
        uploadMessage.classList.remove("progress");
        setUploadAccess(false);
        setUploadAlert(responseData?.message || "Your session has expired. Please enter your password again.", "danger");
      } else {
        uploadMessage.classList.remove("progress");
        setUploadAlert(responseData?.message || "Upload failed. Please try again.", "danger");
        uploadBtn.disabled = fileInput.disabled || fileInput.files.length === 0;
      }

      isUploading = false;
    });

    xhr.addEventListener("error", function() {
      isUploading = false;
      uploadMessage.classList.remove("progress");
      setUploadAlert("Upload failed. Please try again.", "danger");
      uploadBtn.disabled = fileInput.disabled || fileInput.files.length === 0;
    });

    xhr.open("POST", `${backendBase}/api/upload`);
    xhr.withCredentials = true;
    xhr.send(formData);
  } else {
    setUploadAlert("Please select files to upload first.", "danger");
  }
});

document.getElementById("viewFiles").addEventListener("submit", function(e) {
  e.preventDefault();
  loadFiles();
});

async function loadFiles() {
  const filesList = document.getElementById("filesList");
  const fileContainer = document.getElementById("fileContainer");
  const passwordInput = document.getElementById("inputPassword3");
  const password = passwordInput.value.trim();

  if (!password) {
    filesList.innerHTML = `<div class="alert alert-danger d-flex align-items-center" role="alert">
      <svg class="app-icon flex-shrink-0 me-2" role="img" aria-label="Danger:"><use href="#exclamation-triangle-fill"/></svg>
      <div>
        Please enter a password first.
      </div>
    </div>`;
    fileContainer.innerHTML = "";
    fileContainer.hidden = true;
    return;
  }

  fileContainer.innerHTML = "";
  fileContainer.hidden = true;
  filesList.innerHTML = `
      <div class="alert alert-dark d-flex align-items-center" role="alert">
      <svg class="app-icon flex-shrink-0 me-2" role="img" aria-label="Info:"><use href="#info-fill"/></svg>
      <div>
        Loading...
      </div>
      </div>`;
  try {
    const authResult = await authenticatePassword(password, false);
    if (authResult.data.code !== 200 && authResult.data.code !== 201) {
      filesList.innerHTML = `<div class="alert alert-danger d-flex align-items-center" role="alert">
      <svg class="app-icon flex-shrink-0 me-2" role="img" aria-label="Danger:"><use href="#exclamation-triangle-fill"/></svg>
      <div>
        ${authResult.data.message || "Invalid password. Please try again."}
      </div>
    </div>`;
      fileContainer.hidden = true;
      return;
    }

    const res = await fetch(`${backendBase}/api/files`, {
      method: "POST",
      credentials: "include"
    });

    const data = await res.json();
    if (res.status === 401 || data.code === 401) {
      filesList.innerHTML = `<div class="alert alert-danger d-flex align-items-center" role="alert">
      <svg class="app-icon flex-shrink-0 me-2" role="img" aria-label="Danger:"><use href="#exclamation-triangle-fill"/></svg>
      <div>
        ${data.message || "Your session has expired. Please enter your password again."}
      </div>
    </div>`;
      fileContainer.hidden = true;
      return;
    }

    if (!data.files || data.files.length === 0) {
      filesList.innerHTML = `<div class="alert alert-warning d-flex align-items-center" role="alert">
        <svg class="app-icon flex-shrink-0 me-2" role="img" aria-label="Warning:"><use href="#exclamation-triangle-fill"/></svg>
        <div>
          No files found. Please upload some files first.
        </div>
      </div>`;
      fileContainer.hidden = true;
      return;
    }

    filesList.innerHTML = "";

    data.files.forEach(file => {
      const card = document.createElement("article");
      card.className = "card file-item mb-3";
      const viewLink = file.type === "document"
        ? `https://view.officeapps.live.com/op/view.aspx?src=${encodeURIComponent(file.view_url)}`
        : file.view_url;

      let previewHtml = "";
      if (file.type === "image") {
        previewHtml = `<img src="${file.view_url}" alt="${file.name}">`;
      } else if (file.type === "pdf") {
        previewHtml = `<p class="mb-0 text-muted">PDF preview not shown here. Use View File to open it.</p>`;
      } else if (file.type === "document") {
        previewHtml = `<p class="mb-0 text-muted">Document preview is provided via Office Viewer when you click View File.</p>`;
      } else {
        previewHtml = `<p class="mb-0 text-muted">No preview available for this file type.</p>`;
      }

      card.innerHTML = `
      <div class="card-body">
        <div class="d-flex flex-column flex-md-row justify-content-between align-items-md-center gap-2 mb-3">
          <div>
            <h3 class="h6 mb-1">${file.name}</h3>
            <p class="mb-0 text-muted small">Size: ${file.size}</p>
          </div>
          <span class="badge text-bg-light border text-uppercase">${file.type}</span>
        </div>
        <div class="file-preview mb-3">${previewHtml}</div>
        <div class="file-actions">
          <a href="${viewLink}" target="_blank" rel="noopener noreferrer" class="btn btn-sm btn-primary">View File</a>
          <a href="${file.download_url}" target="_blank" rel="noopener noreferrer" class="btn btn-sm btn-outline-secondary"><svg class="app-icon me-1" role="img" aria-label="Download file"><use href="#download"/></svg>Download</a>
        </div>
      </div>
    `;
      fileContainer.appendChild(card);
      fileContainer.hidden = false;
    });
  } catch (error) {
    filesList.innerHTML = `<div class="alert alert-danger d-flex align-items-center" role="alert">
    <svg class="app-icon flex-shrink-0 me-2" role="img" aria-label="Danger:"><use href="#exclamation-triangle-fill"/></svg>
    <div>
      An error occurred while loading files. Please try again.
    </div>
  </div>`;
    fileContainer.hidden = true;
  }
}

setUploadAccess(false);
checkHealth();
