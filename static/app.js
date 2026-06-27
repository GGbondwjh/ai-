const messagesEl = document.querySelector("#messages");
const chatForm = document.querySelector("#chatForm");
const messageInput = document.querySelector("#messageInput");
const chatStatus = document.querySelector("#chatStatus");
const profileForm = document.querySelector("#profileForm");
const profileStatus = document.querySelector("#profileStatus");
const chatTitle = document.querySelector("#chatTitle");

function setStatus(element, text, isError = false) {
  element.textContent = text;
  element.classList.toggle("is-error", isError);
}

function renderMessage(message) {
  const item = document.createElement("article");
  item.className = `message message-${message.role}`;

  const label = document.createElement("span");
  label.className = "message-label";
  label.textContent = message.role === "user" ? "你" : "她";

  const content = document.createElement("p");
  content.textContent = message.content;

  item.append(label, content);
  messagesEl.appendChild(item);
  scrollToLatest();
}

function scrollToLatest() {
  requestAnimationFrame(() => {
    messagesEl.scrollTop = messagesEl.scrollHeight;
  });
}

async function loadProfile() {
  const response = await fetch("/api/profile");
  if (!response.ok) return;
  const profile = await response.json();
  document.querySelector("#profileName").value = profile.name;
  document.querySelector("#profilePersonality").value = profile.personality;
  document.querySelector("#profileNickname").value = profile.user_nickname;
  chatTitle.textContent = `${profile.name}正在等你开口`;
}

async function loadMessages() {
  const response = await fetch("/api/messages");
  if (!response.ok) return;
  const data = await response.json();
  messagesEl.innerHTML = "";

  if (data.messages.length === 0) {
    renderMessage({
      role: "assistant",
      content: "你来啦。我在这里，今晚想听你慢慢说。",
    });
    return;
  }

  data.messages.forEach(renderMessage);
  scrollToLatest();
}

window.addEventListener("resize", scrollToLatest);

profileForm?.addEventListener("submit", async (event) => {
  event.preventDefault();
  setStatus(profileStatus, "正在保存...");

  const payload = {
    name: document.querySelector("#profileName").value.trim(),
    personality: document.querySelector("#profilePersonality").value.trim(),
    user_nickname: document.querySelector("#profileNickname").value.trim(),
  };

  const response = await fetch("/api/profile", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await response.json();

  if (!response.ok) {
    setStatus(profileStatus, data.error || "保存失败。", true);
    return;
  }

  chatTitle.textContent = `${data.name}正在等你开口`;
  setStatus(profileStatus, "设定已保存。");
});

chatForm?.addEventListener("submit", async (event) => {
  event.preventDefault();
  const text = messageInput.value.trim();
  if (!text) return;

  messageInput.value = "";
  setStatus(chatStatus, "她正在认真读你的消息...");

  const pending = { role: "user", content: text };
  renderMessage(pending);

  const response = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message: text }),
  });
  const data = await response.json();

  if (!response.ok) {
    setStatus(chatStatus, data.error || "发送失败，请稍后再试。", true);
    return;
  }

  if (data.reply) {
    renderMessage(data.reply);
  }
  setStatus(chatStatus, "");
});

loadProfile();
loadMessages();
