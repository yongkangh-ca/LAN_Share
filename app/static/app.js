// The main page's behavior: shows the shared board and files, and saves or sends new ones.
//
// templates/index.html loads this file after icons.js (which gives makeIcon).
// It talks to the API in web_app.py. Other devices may change the lists at any
// time, so we ask the server again every few seconds.
//
// The page runs in two places:
//   - the desktop window on the sharing computer (the "owner"): it shows the
//     share address and QR code, and can open files and folders through
//     window.pywebview.api (desktop_bridge.py);
//   - a browser on another device: it shows how long the login lasts, and
//     downloads files. When the login ends, the server answers 401 and we
//     open the login page.

const REFRESH_INTERVAL_MILLISECONDS = 3000;
const TOAST_VISIBLE_MILLISECONDS = 2600;
const TOAST_LEAVE_MILLISECONDS = 200;
const COPIED_ICON_MILLISECONDS = 1500;
const HTTP_UNAUTHORIZED = 401;
const HTTP_CONFLICT = 409;
const MILLISECONDS_PER_SECOND = 1000;
const SECONDS_PER_MINUTE = 60;
const BYTES_PER_KILOBYTE = 1024;
const SIZE_UNITS = ["B", "KB", "MB", "GB", "TB"];
const PERCENT = 100;

// File endings for each file type; the type picks the icon and color (style.css: .type-*).
const FILE_TYPES_BY_EXTENSION = {
  image: ["jpg", "jpeg", "png", "gif", "webp", "bmp", "svg", "heic", "avif", "ico"],
  video: ["mp4", "mkv", "mov", "avi", "webm", "wmv", "flv", "m4v"],
  audio: ["mp3", "wav", "flac", "aac", "ogg", "m4a", "wma", "opus"],
  archive: ["zip", "rar", "7z", "tar", "gz", "bz2", "xz", "iso"],
  document: ["pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "txt", "md", "csv", "rtf", "odt", "epub"],
  code: ["py", "js", "ts", "html", "css", "json", "xml", "yaml", "yml", "toml", "sh", "bat", "ps1", "c", "cpp", "java", "go", "rs"],
};
// Pictures that browsers can show as a small preview.
const PREVIEWABLE_IMAGE_EXTENSIONS = ["jpg", "jpeg", "png", "gif", "webp", "bmp", "svg", "avif", "ico"];

const page = {
  loginTimer: document.getElementById("login-timer"),
  logoutForm: document.getElementById("logout-form"),
  connectCard: document.getElementById("connect-card"),
  qrCode: document.getElementById("qr-code"),
  shareUrl: document.getElementById("share-url"),
  otherAddresses: document.getElementById("other-addresses"),
  copyShareUrlButton: document.getElementById("copy-share-url-button"),
  openFolderButton: document.getElementById("open-folder-button"),
  openSettingsButton: document.getElementById("open-settings-button"),
  boardText: document.getElementById("board-text"),
  boardStatus: document.getElementById("board-status"),
  boardNotice: document.getElementById("board-notice"),
  boardNoticeText: document.getElementById("board-notice-text"),
  loadTheirVersionButton: document.getElementById("load-their-version-button"),
  copyBoardButton: document.getElementById("copy-board-button"),
  saveBoardButton: document.getElementById("save-board-button"),
  pasteButton: document.getElementById("paste-button"),
  fileInput: document.getElementById("file-input"),
  uploadList: document.getElementById("upload-list"),
  fileList: document.getElementById("file-list"),
  fileCount: document.getElementById("file-count"),
  filesTotalSize: document.getElementById("files-total-size"),
  dropOverlay: document.getElementById("drop-overlay"),
  toastArea: document.getElementById("toast-area"),
};

let isOwner = false;
let loginEndsAtMilliseconds = null;
// The board as the server last sent it, and a newer one that arrived while the user was typing.
let savedBoard = null;
let newerBoardFromOthers = null;
// What the file list showed last time. Redrawing a list that did not change
// would clear the text the user is selecting in it.
let lastFilesAnswer = "";

// ----- Talking to the server and to the desktop window -----

function openLoginPage() {
  window.location.href = "/login";
}

async function callApi(method, url, jsonBody) {
  const options = { method: method, headers: {} };
  if (jsonBody !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(jsonBody);
  }
  const response = await fetch(url, options);
  if (response.status === HTTP_UNAUTHORIZED) {
    openLoginPage();
    throw new Error("Your login has ended.");
  }
  const answer = await response.json();
  if (!response.ok) {
    throw new Error(answer.error || "The server could not do this. Try again.");
  }
  return answer;
}

// Runs a method of desktop_bridge.py. It returns "" when all went well, or a message.
async function callDesktop(methodName, ...methodArguments) {
  if (!window.pywebview || !window.pywebview.api) {
    showToast("This only works in the LAN Share window on the sharing computer.", true);
    return;
  }
  const problem = await window.pywebview.api[methodName](...methodArguments);
  if (problem) showToast(problem, true);
}

// ----- Small helpers -----

function showToast(text, isError) {
  const toast = document.createElement("div");
  toast.className = isError ? "toast is-error" : "toast";
  toast.append(makeIcon(isError ? "alert" : "check"), text);
  page.toastArea.append(toast);
  setTimeout(() => {
    toast.classList.add("is-leaving");
    setTimeout(() => toast.remove(), TOAST_LEAVE_MILLISECONDS);
  }, TOAST_VISIBLE_MILLISECONDS);
}

function formatSize(sizeInBytes) {
  let size = sizeInBytes;
  let unitIndex = 0;
  while (size >= BYTES_PER_KILOBYTE && unitIndex < SIZE_UNITS.length - 1) {
    size = size / BYTES_PER_KILOBYTE;
    unitIndex = unitIndex + 1;
  }
  const digits = unitIndex === 0 ? 0 : 1;
  return size.toFixed(digits) + " " + SIZE_UNITS[unitIndex];
}

function isSameDay(firstDate, secondDate) {
  return firstDate.toDateString() === secondDate.toDateString();
}

// "Today 14:05", "Yesterday 09:30" or "Dec 3, 18:12".
function formatTime(unixSeconds) {
  const date = new Date(unixSeconds * MILLISECONDS_PER_SECOND);
  const clockTime = date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  const yesterday = new Date();
  yesterday.setDate(yesterday.getDate() - 1);
  if (isSameDay(date, new Date())) return "Today " + clockTime;
  if (isSameDay(date, yesterday)) return "Yesterday " + clockTime;
  return date.toLocaleDateString([], { month: "short", day: "numeric" }) + ", " + clockTime;
}

function makeIconButton(iconName, tooltip, onClick, extraClass) {
  const button = document.createElement("button");
  button.className = extraClass ? "icon-button " + extraClass : "icon-button";
  button.title = tooltip;
  button.setAttribute("aria-label", tooltip);
  button.append(makeIcon(iconName));
  button.addEventListener("click", onClick);
  return button;
}

// Shows a green check on the button for a moment, so the user sees it worked.
function showDoneOnButton(button) {
  const originalIcon = button.querySelector("svg");
  button.replaceChildren(makeIcon("check"));
  button.classList.add("is-done");
  setTimeout(() => {
    button.replaceChildren(originalIcon);
    button.classList.remove("is-done");
  }, COPIED_ICON_MILLISECONDS);
}

function makeEmptyState(iconName, title, hint) {
  const item = document.createElement("li");
  item.className = "empty-state";
  const titleElement = document.createElement("strong");
  titleElement.textContent = title;
  item.append(makeIcon(iconName), titleElement, hint);
  return item;
}

// ----- Copying text -----

// navigator.clipboard only works on HTTPS or on this computer. Over plain HTTP
// on the network it is missing, so we fall back to the older "copy" command.
async function copyTextToClipboard(text) {
  if (navigator.clipboard && window.isSecureContext) {
    await navigator.clipboard.writeText(text);
    return;
  }
  const hiddenTextArea = document.createElement("textarea");
  hiddenTextArea.value = text;
  hiddenTextArea.style.position = "fixed";
  hiddenTextArea.style.opacity = "0";
  document.body.append(hiddenTextArea);
  hiddenTextArea.select();
  const didCopy = document.execCommand("copy");
  hiddenTextArea.remove();
  if (!didCopy) throw new Error("This browser did not allow copying. Select the text and copy it by hand.");
}

async function copyWithFeedback(text, button) {
  try {
    await copyTextToClipboard(text);
    showDoneOnButton(button);
  } catch (error) {
    showToast(error.message, true);
  }
}

// ----- Session: owner window or a logged-in device -----

async function loadSession() {
  const answer = await callApi("GET", "/api/session");
  isOwner = answer.isOwner;
  if (isOwner) {
    page.connectCard.hidden = false;
    await loadShareInfo();
  } else {
    page.logoutForm.hidden = false;
    page.loginTimer.hidden = false;
    loginEndsAtMilliseconds = Date.now() + answer.secondsLeft * MILLISECONDS_PER_SECOND;
    showLoginTimeLeft();
  }
  // Reading the clipboard needs a secure page (HTTPS or this computer).
  page.pasteButton.hidden = !(navigator.clipboard && navigator.clipboard.readText && window.isSecureContext);
}

function showLoginTimeLeft() {
  if (loginEndsAtMilliseconds === null) return;
  const secondsLeft = Math.max(0, Math.round((loginEndsAtMilliseconds - Date.now()) / MILLISECONDS_PER_SECOND));
  if (secondsLeft === 0) return openLoginPage();
  const minutes = Math.floor(secondsLeft / SECONDS_PER_MINUTE);
  const seconds = String(secondsLeft % SECONDS_PER_MINUTE).padStart(2, "0");
  // The label is hidden on phones (style.css), where only the time fits.
  const label = document.createElement("span");
  label.className = "timer-label";
  label.textContent = "Logged in for";
  page.loginTimer.replaceChildren(makeIcon("clock"), label, minutes + ":" + seconds);
  page.loginTimer.title = "After this time, the password is needed again.";
}

async function loadShareInfo() {
  const answer = await callApi("GET", "/api/share-info");
  if (answer.shareUrls.length === 0) {
    page.shareUrl.textContent = "No network found";
    page.otherAddresses.textContent = "Connect this computer to Wi-Fi or a network cable, then restart LAN Share.";
    return;
  }
  page.shareUrl.textContent = answer.shareUrls[0];
  page.qrCode.innerHTML = answer.qrCodeSvg;
  const otherUrls = answer.shareUrls.slice(1);
  page.otherAddresses.textContent = otherUrls.length > 0 ? "Also: " + otherUrls.join("  ·  ") : "";
}

// ----- Shared board -----
//
// The board is one text that every device edits. We remember the last version
// the server sent ("savedBoard"). The text box "has unsaved changes" when it
// differs from that. While it has unsaved changes, a newer version from another
// device does not replace what the user typed; we only show a notice.

function hasUnsavedChanges() {
  return savedBoard !== null && page.boardText.value !== savedBoard.text;
}

// Grows the text box with its text, so the whole board is visible without scrolling inside it.
function fitBoardHeight() {
  page.boardText.style.height = "auto";
  page.boardText.style.height = page.boardText.scrollHeight + "px";
}

function showBoardStatus() {
  page.saveBoardButton.disabled = !hasUnsavedChanges();
  page.boardStatus.classList.toggle("is-unsaved", hasUnsavedChanges());
  if (hasUnsavedChanges()) {
    page.boardStatus.textContent = "Unsaved changes";
  } else if (savedBoard && savedBoard.updatedBy) {
    page.boardStatus.textContent = "Saved by " + savedBoard.updatedBy + "  ·  " + formatTime(savedBoard.updatedAt);
  } else {
    page.boardStatus.textContent = "";
  }
}

// Puts a board from the server into the text box, and keeps the cursor where it was.
function showBoardText(board) {
  const cursorStart = page.boardText.selectionStart;
  const cursorEnd = page.boardText.selectionEnd;
  page.boardText.value = board.text;
  if (document.activeElement === page.boardText) {
    page.boardText.setSelectionRange(cursorStart, cursorEnd);
  }
  savedBoard = board;
  newerBoardFromOthers = null;
  page.boardNotice.hidden = true;
  fitBoardHeight();
  showBoardStatus();
}

function showNewerBoardNotice(board) {
  newerBoardFromOthers = board;
  // The time goes in brackets: some languages write it as "07:25 p.m.", which ends with a dot.
  page.boardNoticeText.textContent = (board.updatedBy || "Another device") + " saved a newer version ("
    + formatTime(board.updatedAt) + "). Your unsaved text is kept.";
  page.boardNotice.hidden = false;
}

async function loadBoard() {
  const board = await callApi("GET", "/api/board");
  const knownVersion = newerBoardFromOthers ? newerBoardFromOthers.version : (savedBoard ? savedBoard.version : -1);
  if (board.version === knownVersion) return;
  if (hasUnsavedChanges()) {
    showNewerBoardNotice(board);
  } else {
    showBoardText(board);
  }
}

async function saveBoard() {
  if (!hasUnsavedChanges()) return;
  page.saveBoardButton.disabled = true;
  const response = await fetch("/api/board", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text: page.boardText.value, baseVersion: savedBoard.version }),
  });
  if (response.status === HTTP_UNAUTHORIZED) return openLoginPage();
  const answer = await response.json();
  if (response.status === HTTP_CONFLICT) {
    // Save on top of the newer version next time; the user has now been told about it.
    savedBoard = answer.board;
    showNewerBoardNotice(answer.board);
    showToast(answer.error, true);
  } else if (!response.ok) {
    showToast(answer.error || "The board could not be saved. Try again.", true);
  } else {
    showBoardText(answer);
    showToast("Saved for every device");
  }
  showBoardStatus();
}

function loadTheirVersion() {
  if (newerBoardFromOthers) showBoardText(newerBoardFromOthers);
}

async function pasteIntoBoard() {
  try {
    const pastedText = await navigator.clipboard.readText();
    page.boardText.focus();
    page.boardText.setRangeText(pastedText, page.boardText.selectionStart, page.boardText.selectionEnd, "end");
    fitBoardHeight();
    showBoardStatus();
  } catch (error) {
    showToast("Could not read your clipboard. Press Ctrl+V in the board instead.", true);
  }
}

function setUpBoard() {
  page.boardText.addEventListener("input", () => {
    fitBoardHeight();
    showBoardStatus();
  });
  page.boardText.addEventListener("keydown", (event) => {
    const isSaveShortcut = event.ctrlKey && (event.key === "s" || event.key === "S" || event.key === "Enter");
    if (!isSaveShortcut) return;
    // Without preventDefault, Ctrl+S would open the browser's "save page" window.
    event.preventDefault();
    saveBoard();
  });
  page.saveBoardButton.addEventListener("click", saveBoard);
  page.copyBoardButton.addEventListener("click", () => copyWithFeedback(page.boardText.value, page.copyBoardButton));
  page.pasteButton.addEventListener("click", pasteIntoBoard);
  page.loadTheirVersionButton.addEventListener("click", loadTheirVersion);
  // Warn before closing the tab when the board has unsaved changes.
  window.addEventListener("beforeunload", (event) => {
    if (hasUnsavedChanges()) event.preventDefault();
  });
}

// ----- Shared files -----

function getExtension(fileName) {
  const dotIndex = fileName.lastIndexOf(".");
  return dotIndex === -1 ? "" : fileName.slice(dotIndex + 1).toLowerCase();
}

function findFileType(fileName) {
  const extension = getExtension(fileName);
  for (const [fileType, extensions] of Object.entries(FILE_TYPES_BY_EXTENSION)) {
    if (extensions.includes(extension)) return fileType;
  }
  return "file";
}

function fileUrl(fileName) {
  return "/files/" + encodeURIComponent(fileName);
}

function makeFileThumb(sharedFile) {
  const fileType = findFileType(sharedFile.name);
  const thumb = document.createElement("span");
  thumb.className = "file-thumb type-" + fileType;
  if (PREVIEWABLE_IMAGE_EXTENSIONS.includes(getExtension(sharedFile.name))) {
    const preview = document.createElement("img");
    preview.src = fileUrl(sharedFile.name) + "?view=1";
    preview.alt = "";
    preview.loading = "lazy";
    // If the picture cannot be shown, show the type icon instead.
    preview.addEventListener("error", () => thumb.replaceChildren(makeIcon(fileType)));
    thumb.append(preview);
  } else {
    thumb.append(makeIcon(fileType));
  }
  return thumb;
}

function openSharedFile(fileName) {
  if (isOwner) {
    callDesktop("open_file", fileName);
  } else {
    window.open(fileUrl(fileName) + "?view=1", "_blank");
  }
}

function makeFileActions(sharedFile) {
  const actions = document.createElement("div");
  actions.className = "file-actions";
  if (isOwner) {
    actions.append(
      makeIconButton("openExternal", "Open", () => callDesktop("open_file", sharedFile.name)),
      makeIconButton("folder", "Show in folder", () => callDesktop("show_file_in_folder", sharedFile.name)),
    );
  } else {
    actions.append(makeIconButton("download", "Download", () => { window.location.href = fileUrl(sharedFile.name); }));
  }
  actions.append(makeIconButton("trash", "Delete for everyone", () => deleteSharedFile(sharedFile.name), "danger"));
  return actions;
}

function makeFileItem(sharedFile) {
  const item = document.createElement("li");
  item.className = "file-row";

  const info = document.createElement("div");
  info.className = "file-info";
  const nameButton = document.createElement("button");
  nameButton.className = "file-name";
  nameButton.textContent = sharedFile.name;
  nameButton.title = sharedFile.name;
  nameButton.addEventListener("click", () => openSharedFile(sharedFile.name));
  const meta = document.createElement("span");
  meta.className = "item-meta";
  meta.textContent = formatSize(sharedFile.sizeInBytes) + "  ·  " + formatTime(sharedFile.modifiedAt);
  info.append(nameButton, meta);

  item.append(makeFileThumb(sharedFile), info, makeFileActions(sharedFile));
  return item;
}

async function loadFiles() {
  const answer = await callApi("GET", "/api/files");
  const answerText = JSON.stringify(answer);
  if (answerText === lastFilesAnswer) return;
  lastFilesAnswer = answerText;

  page.fileCount.textContent = answer.files.length;
  const totalBytes = answer.files.reduce((sum, sharedFile) => sum + sharedFile.sizeInBytes, 0);
  page.filesTotalSize.textContent = answer.files.length > 0 ? formatSize(totalBytes) + " in total" : "";
  if (answer.files.length === 0) {
    page.fileList.replaceChildren(makeEmptyState("inbox", "No files yet", "Drop files anywhere in this window to share them."));
    return;
  }
  page.fileList.replaceChildren(...answer.files.map(makeFileItem));
}

async function deleteSharedFile(fileName) {
  if (!confirm('Delete "' + fileName + '" for every device?')) return;
  try {
    await callApi("DELETE", "/api/files/" + encodeURIComponent(fileName));
    await loadFiles();
  } catch (error) {
    showToast(error.message, true);
  }
}

// ----- Uploading -----

function makeUploadItem(chosenFiles) {
  const item = document.createElement("div");
  item.className = "upload-item";
  const line = document.createElement("div");
  line.className = "upload-line";
  const name = document.createElement("span");
  name.className = "upload-name";
  name.textContent = chosenFiles.length === 1 ? chosenFiles[0].name : chosenFiles.length + " files";
  const percent = document.createElement("span");
  percent.className = "upload-percent";
  percent.textContent = "Starting...";
  line.append(name, percent);
  const track = document.createElement("div");
  track.className = "progress-track";
  const fill = document.createElement("div");
  fill.className = "progress-fill";
  track.append(fill);
  item.append(line, track);
  return { item: item, percent: percent, fill: fill };
}

function finishUpload(request, uploadView) {
  uploadView.item.remove();
  if (request.status === HTTP_UNAUTHORIZED) return openLoginPage();
  let answer = {};
  try {
    answer = JSON.parse(request.responseText);
  } catch (parseError) {
    // Not JSON (for example an error page): the message below is used.
  }
  if (request.status >= 200 && request.status < 300) {
    const count = answer.savedNames.length;
    showToast(count === 1 ? "Shared " + answer.savedNames[0] : "Shared " + count + " files");
  } else {
    showToast(answer.error || "The upload failed. Try again.", true);
  }
  loadFiles().catch(() => {});
}

// fetch() cannot report upload progress, so uploads use the older XMLHttpRequest.
function uploadFiles(chosenFiles) {
  if (chosenFiles.length === 0) return;
  const formData = new FormData();
  for (const chosenFile of chosenFiles) formData.append("files", chosenFile);

  const uploadView = makeUploadItem(chosenFiles);
  page.uploadList.append(uploadView.item);

  const request = new XMLHttpRequest();
  request.open("POST", "/api/files");
  request.upload.addEventListener("progress", (event) => {
    if (!event.lengthComputable) return;
    const percent = Math.round((event.loaded / event.total) * PERCENT);
    uploadView.fill.style.width = percent + "%";
    uploadView.percent.textContent = percent + "%  ·  " + formatSize(event.loaded) + " / " + formatSize(event.total);
  });
  request.addEventListener("load", () => finishUpload(request, uploadView));
  request.addEventListener("error", () => {
    uploadView.item.remove();
    showToast("The upload stopped. Check the network connection, then try again.", true);
  });
  request.send(formData);
}

// ----- Dropping files anywhere on the page -----

// dragenter and dragleave fire for every element under the pointer, so we count them.
let dragDepth = 0;

function isDraggingFiles(event) {
  return event.dataTransfer && Array.from(event.dataTransfer.types).includes("Files");
}

function setUpFileDropping() {
  window.addEventListener("dragenter", (event) => {
    if (!isDraggingFiles(event)) return;
    dragDepth = dragDepth + 1;
    page.dropOverlay.hidden = false;
  });
  window.addEventListener("dragleave", (event) => {
    if (!isDraggingFiles(event)) return;
    dragDepth = Math.max(0, dragDepth - 1);
    if (dragDepth === 0) page.dropOverlay.hidden = true;
  });
  // Without preventDefault the browser would open the dropped file itself.
  window.addEventListener("dragover", (event) => event.preventDefault());
  window.addEventListener("drop", (event) => {
    event.preventDefault();
    dragDepth = 0;
    page.dropOverlay.hidden = true;
    if (isDraggingFiles(event)) uploadFiles(Array.from(event.dataTransfer.files));
  });
}

// ----- Start -----

function refreshLists() {
  loadBoard().catch(() => {});
  loadFiles().catch(() => {});
}

function setUpButtons() {
  page.fileInput.addEventListener("change", () => {
    uploadFiles(Array.from(page.fileInput.files));
    page.fileInput.value = "";
  });
  page.copyShareUrlButton.addEventListener("click", () => copyWithFeedback(page.shareUrl.textContent, page.copyShareUrlButton));
  page.openFolderButton.addEventListener("click", () => callDesktop("open_uploads_folder"));
  page.openSettingsButton.addEventListener("click", async () => {
    await callDesktop("open_settings_file");
    showToast("Save the file, then close and open LAN Share again to use the new settings.");
  });
}

async function start() {
  setUpButtons();
  setUpBoard();
  setUpFileDropping();
  // The session tells if this is the owner window, which changes the file buttons.
  await loadSession().catch(() => {});
  refreshLists();
  setInterval(refreshLists, REFRESH_INTERVAL_MILLISECONDS);
  setInterval(showLoginTimeLeft, MILLISECONDS_PER_SECOND);
}

start();
