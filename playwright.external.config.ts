import { defineConfig } from "@playwright/test";
import base from "./playwright.config";

// Only for an already-running instance owned by the verification command.
export default defineConfig({ ...base, webServer: undefined });
