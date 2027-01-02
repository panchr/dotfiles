import { execFile } from "node:child_process";

// The callback takes the error when noti is missing, which would otherwise
// bring down OpenCode's server.
const notify = (message) =>
  execFile("noti", ["--title", "opencode", "--message", message], () => {});

export default {
  id: "dotfiles.notification",
  setup: (ctx) => {
    const projectDir = ctx.location.directory;
    const controller = new AbortController();
    // Each running session and its parent. Subagents run in the background, so
    // a session goes idle while it still waits for them, not for the user.
    const running = new Map();

    const handle = async ({ type, data: { sessionID } }) => {
      const session = await ctx.session
        .get({ sessionID })
        .catch(() => undefined);
      // One server runs every project, and each project's copy of this plugin
      // hears all of their events.
      if (session?.location.directory !== projectDir) return;

      if (type === "session.execution.started") {
        running.set(sessionID, session.parentID);
        return;
      }
      if (type === "permission.asked") {
        notify(`Waiting for permission... (${projectDir})`);
        return;
      }

      running.delete(sessionID);
      if (type === "session.execution.failed") {
        notify(`Session error (${projectDir})`);
      }
      if (type === "session.execution.succeeded") {
        // Only notify for primary sessions, not subagents.
        if (session.parentID) return;
        if ([...running.values()].includes(sessionID)) return;
        notify(`Waiting for user... (${projectDir})`);
      }
    };

    const listen = async () => {
      const events = ctx.event.subscribe({
        types: [
          "session.execution.started",
          "session.execution.succeeded",
          "session.execution.failed",
          "session.execution.interrupted",
          "permission.asked",
        ],
        signal: controller.signal,
      });
      for await (const event of events) await handle(event);
    };
    listen().catch((error) => {
      if (!controller.signal.aborted) console.error("notification:", error);
    });

    return () => controller.abort();
  },
};
