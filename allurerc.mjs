import { defineConfig } from "allure";

const accessToken = process.env.ALLURE_STORAGE_TOKEN;
const reportName = process.env.REPORT_NAME ?? "parallel-check";

export default defineConfig({
  name: reportName,
  output: "./out",
  plugins: {
    classic: { options: { reportName, reportLanguage: "en", publish: Boolean(accessToken) } },
  },
  ...(accessToken ? { allureService: { accessToken } } : {}),
});
