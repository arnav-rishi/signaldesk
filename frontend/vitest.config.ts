import { defineConfig } from 'vitest/config'

// Kept separate from vite.config.ts: unit tests need no React plugin (esbuild handles TSX via tsconfig).
export default defineConfig({
  test: { environment: 'jsdom', globals: true, setupFiles: ['./src/test/setup.ts'], include: ['src/**/*.test.{ts,tsx}'] },
})
