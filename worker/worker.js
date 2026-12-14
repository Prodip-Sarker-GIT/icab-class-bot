// ICAB Class Bot — Cloudflare Worker (Telegram webhook)
// Secrets (wrangler secret put): BOT_TOKEN, ADMIN_CHAT_ID, GITHUB_TOKEN, GITHUB_REPO
// KV binding: STATE (status + recordings index)

const SCHEDULE = [
  { subject: "Accounting", teacher: "Sajedul Alam Mazumder ACA", days: "Mon, Fri", time: "19:00-22:00" },
  { subject: "Business Law", teacher: "Shubhra Paul ACA", days: "Sat", time: "19:00-22:00" },
];

async function tg(env, method, payload) {
  const r = await fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/${method}`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(payload),
  });
  return r.json();
}

function menu() {
  return {
    inline_keyboard: [
      [{ text: "📅 Schedule", callback_data: "schedule" }, { text: "🔴 Status", callback_data: "status" }],
      [{ text: "🎬 Recordings", callback_data: "recordings" }, { text: "▶️ Record now", callback_data: "record_now" }],
    ],
  };
}

async function reply(env, chatId, text) {
  await tg(env, "sendMessage", { chat_id: chatId, text, parse_mode: "HTML", reply_markup: menu() });
}

async function handleCommand(env, chatId, cmd) {
  if (cmd === "/start" || cmd === "/menu") {
    await reply(env, chatId, "🎓 <b>ICAB Class Bot</b>\nClass notice, join update, recording ar Drive link — sob ekhane pabe.");
  } else if (cmd === "/schedule") {
    const lines = SCHEDULE.map(c => `• <b>${c.subject}</b> (${c.teacher})\n  ${c.days} · ${c.time} · join 18:50`);
    await reply(env, chatId, "📅 <b>Class Schedule</b>\n" + lines.join("\n"));
  } else if (cmd === "/status") {
    const s = (await env.STATE.get("status")) || "Idle — ekhon kono class cholche na.";
    await reply(env, chatId, "🔴 <b>Status</b>\n" + s);
  } else if (cmd === "/recordings") {
    const raw = await env.STATE.get("recordings");
    const list = raw ? JSON.parse(raw) : [];
    if (!list.length) return reply(env, chatId, "🎬 Ekhono kono recording nei.");
    const lines = list.slice(-10).reverse().map(r => `• ${r.date} ${r.subject}\n  ${r.drive_url}`);
    await reply(env, chatId, "🎬 <b>Recordings</b>\n" + lines.join("\n"));
  } else if (cmd === "/record") {
    await triggerRecord(env, chatId);
  } else {
    await reply(env, chatId, "Command bujhlam na. /menu dao.");
  }
}

async function triggerRecord(env, chatId) {
  const r = await fetch(
    `https://api.github.com/repos/${env.GITHUB_REPO}/actions/workflows/record-class.yml/dispatches`,
    {
      method: "POST",
      headers: {
        authorization: `Bearer ${env.GITHUB_TOKEN}`,
        accept: "application/vnd.github+json",
        "user-agent": "icab-class-bot",
      },
      body: JSON.stringify({ ref: "main", inputs: { subject: "Accounting" } }),
    }
  );
  await reply(env, chatId, r.status === 204
    ? "▶️ Recording job start korechi. Join hole update pabe."
    : `⚠️ Job start hoyni (HTTP ${r.status}). GitHub token/repo check koro.`);
}

// Internal endpoint: GitHub Actions posts status updates here (shared secret header)
async function handleNotify(request, env) {
  if (request.headers.get("x-notify-secret") !== env.NOTIFY_SECRET) {
    return new Response("forbidden", { status: 403 });
  }
  const body = await request.json();
  if (body.status) await env.STATE.put("status", body.status);
  if (body.recording) {
    const raw = await env.STATE.get("recordings");
    const list = raw ? JSON.parse(raw) : [];
    if (!list.some(r => r.drive_url === body.recording.drive_url)) list.push(body.recording);
    await env.STATE.put("recordings", JSON.stringify(list));
  }
  if (body.message) {
    await tg(env, "sendMessage", { chat_id: env.ADMIN_CHAT_ID, text: body.message, parse_mode: "HTML" });
  }
  return new Response("ok");
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === "/notify" && request.method === "POST") return handleNotify(request, env);
    if (url.pathname === "/config") {
      if (request.headers.get("x-notify-secret") !== env.NOTIFY_SECRET) {
        return new Response("forbidden", { status: 403 });
      }
      if (request.method === "POST") {
        await env.STATE.put("rclone_config", await request.text());
        return new Response("stored");
      }
      const cfg = await env.STATE.get("rclone_config");
      return cfg ? new Response(cfg) : new Response("not set", { status: 404 });
    }
    if (request.method !== "POST") return new Response("ICAB Class Bot running");
    const update = await request.json();
    const msg = update.message;
    const cb = update.callback_query;
    const chatId = msg?.chat?.id ?? cb?.message?.chat?.id;
    if (!chatId || String(chatId) !== String(env.ADMIN_CHAT_ID)) return new Response("ok");
    if (cb) {
      await tg(env, "answerCallbackQuery", { callback_query_id: cb.id });
      const map = { schedule: "/schedule", status: "/status", recordings: "/recordings", record_now: "/record" };
      await handleCommand(env, chatId, map[cb.data] || "/menu");
    } else if (msg?.text) {
      await handleCommand(env, chatId, msg.text.trim().split(/\s+/)[0].toLowerCase());
    }
    return new Response("ok");
  },

  // Cron: pre-class notice (configure in wrangler.toml, times in UTC)
  async scheduled(event, env) {
    const lines = SCHEDULE.map(c => `• ${c.subject} — ${c.time}`);
    await tg(env, "sendMessage", {
      chat_id: env.ADMIN_CHAT_ID,
      text: "⏰ <b>Class notice</b>\nAaj class ache:\n" + lines.join("\n") + "\nJoin hobe 18:50-e, update pabe.",
      parse_mode: "HTML",
    });
  },
};
