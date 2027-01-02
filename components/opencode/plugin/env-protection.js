export default {
  id: "dotfiles.env-protection",
  setup: async (ctx) => {
    await ctx.tool.hook("execute.before", ({ tool, input }) => {
      // Look at the whole input rather than its path field: OpenCode renamed
      // that field once, and a check on the old name lets every read through.
      if (tool === "read" && JSON.stringify(input).includes(".env")) {
        throw new Error("Do not read .env files")
      }
    })
  },
}
