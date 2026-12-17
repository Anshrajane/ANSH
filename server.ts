import { execFile } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { promisify } from "node:util";
import express from "express";
import multer from "multer";

const execFileAsync = promisify(execFile);

const ROOT_DIR = process.cwd();
const DECA_PROJECT_DIR = path.join(ROOT_DIR, "deca_project");
const PORT = 3000;

async function runDecaCli(args: string[]): Promise<string> {
  const { stdout } = await execFileAsync("python3", ["-m", "deca.cli", ...args], {
    cwd: DECA_PROJECT_DIR,
    env: {
      ...process.env,
      PYTHONPATH: DECA_PROJECT_DIR,
      PYTHONDONTWRITEBYTECODE: "1",
    },
    maxBuffer: 50 * 1024 * 1024,
  });
  return stdout;
}

function safeMkdirTemp(prefix: string): string {
  return fs.mkdtempSync(path.join(os.tmpdir(), prefix));
}

function safeRmDir(dirPath: string): void {
  try {
    fs.rmSync(dirPath, { recursive: true, force: true });
  } catch {
    // Ignore cleanup errors
  }
}

async function startServer() {
  const app = express();
  app.use(express.json({ limit: "30mb" }));

  const upload = multer({
    storage: multer.memoryStorage(),
    limits: {
      fileSize: 100 * 1024 * 1024,
      files: 20,
    },
  });

  app.get("/api/health", async (_req, res) => {
    try {
      const { stdout } = await execFileAsync("python3", ["--version"]);
      res.json({
        ok: true,
        pythonVersion: stdout.trim(),
        engine: "deca_project (Python)",
      });
    } catch (err) {
      res.status(500).json({ ok: false, error: String(err) });
    }
  });

  app.post("/api/sample", async (req, res) => {
    const scenario = req.body?.scenario === "clean" ? "clean" : "inconsistent";
    try {
      const raw = await runDecaCli(["sample", "--scenario", scenario]);
      res.json(JSON.parse(raw));
    } catch (err) {
      res.status(500).json({ error: `Python DECA engine failed: ${String(err)}` });
    }
  });

  app.post("/api/analyze", upload.array("files", 20), async (req, res) => {
    const uploaded = (req.files as Express.Multer.File[] | undefined) || [];
    if (uploaded.length === 0) {
      res.status(400).json({ error: "No evidence files uploaded." });
      return;
    }

    const tmpDir = safeMkdirTemp("deca_ingest_");
    try {
      const filePaths: string[] = [];
      for (const f of uploaded) {
        const cleanName = path.basename(f.originalname || "evidence.bin").replace(/[^a-zA-Z0-9._-]/g, "_");
        const dest = path.join(tmpDir, cleanName);
        fs.writeFileSync(dest, f.buffer);
        filePaths.push(dest);
      }
      const raw = await runDecaCli(["analyze", "--files", ...filePaths]);
      res.json(JSON.parse(raw));
    } catch (err) {
      res.status(500).json({ error: `Analysis pipeline error: ${String(err)}` });
    } finally {
      safeRmDir(tmpDir);
    }
  });

  app.get("/api/templates/:kind", async (req, res) => {
    const kind = req.params.kind;
    if (kind !== "mft" && kind !== "usn") {
      res.status(404).json({ error: "Unknown template kind" });
      return;
    }
    try {
      const pyCode =
        kind === "mft"
          ? "from deca.sample_data.templates import MFT_TEMPLATE_CSV; print(MFT_TEMPLATE_CSV, end='')"
          : "from deca.sample_data.templates import USN_TEMPLATE_CSV; print(USN_TEMPLATE_CSV, end='')";
      const { stdout } = await execFileAsync("python3", ["-c", pyCode], {
        cwd: DECA_PROJECT_DIR,
        env: { ...process.env, PYTHONPATH: DECA_PROJECT_DIR },
      });
      res.setHeader("Content-Type", "text/csv; charset=utf-8");
      res.setHeader(
        "Content-Disposition",
        `attachment; filename="mftecmd_${kind}_template.csv"`
      );
      res.send(stdout);
    } catch (err) {
      res.status(500).json({ error: String(err) });
    }
  });

  app.post("/api/export/csv", async (req, res) => {
    const tmpDir = safeMkdirTemp("deca_csv_");
    try {
      const inJson = path.join(tmpDir, "analysis.json");
      const outCsv = path.join(tmpDir, "findings.csv");
      fs.writeFileSync(inJson, JSON.stringify(req.body || {}), "utf-8");
      await runDecaCli(["export-csv", "--input", inJson, "--output", outCsv]);
      const csvText = fs.readFileSync(outCsv, "utf-8");
      res.setHeader("Content-Type", "text/csv; charset=utf-8");
      res.setHeader("Content-Disposition", 'attachment; filename="deca_findings.csv"');
      res.send(csvText);
    } catch (err) {
      res.status(500).json({ error: `CSV export error: ${String(err)}` });
    } finally {
      safeRmDir(tmpDir);
    }
  });

  app.post("/api/export/pdf", async (req, res) => {
    const tmpDir = safeMkdirTemp("deca_pdf_");
    try {
      const inJson = path.join(tmpDir, "analysis.json");
      const outPdf = path.join(tmpDir, "report.pdf");
      fs.writeFileSync(inJson, JSON.stringify(req.body || {}), "utf-8");
      await runDecaCli(["export-pdf", "--input", inJson, "--output", outPdf]);
      const pdfBytes = fs.readFileSync(outPdf);
      res.setHeader("Content-Type", "application/pdf");
      res.setHeader("Content-Disposition", 'attachment; filename="deca_forensic_report.pdf"');
      res.send(pdfBytes);
    } catch (err) {
      res.status(500).json({ error: `PDF export error: ${String(err)}` });
    } finally {
      safeRmDir(tmpDir);
    }
  });

  app.get("/api/export/python-project", async (_req, res) => {
    const tmpDir = safeMkdirTemp("deca_zip_");
    try {
      const outZip = path.join(tmpDir, "deca_project.zip");
      await runDecaCli(["export-project-zip", "--output", outZip]);
      const zipBytes = fs.readFileSync(outZip);
      res.setHeader("Content-Type", "application/zip");
      res.setHeader("Content-Disposition", 'attachment; filename="deca_project_windows11.zip"');
      res.send(zipBytes);
    } catch (err) {
      res.status(500).json({ error: `Project export error: ${String(err)}` });
    } finally {
      safeRmDir(tmpDir);
    }
  });

  app.get("/api/python-files", (_req, res) => {
    const files: string[] = [];
    function walk(dir: string) {
      for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
        if (entry.name === "__pycache__" || entry.name === ".pytest_cache") continue;
        const full = path.join(dir, entry.name);
        if (entry.isDirectory()) walk(full);
        else files.push(path.relative(DECA_PROJECT_DIR, full).replace(/\\/g, "/"));
      }
    }
    walk(DECA_PROJECT_DIR);
    res.json({ files: files.sort() });
  });

  if (process.env.NODE_ENV !== "production") {
    const { createServer } = await import("vite");
    const vite = await createServer({
      server: { middlewareMode: true },
      appType: "spa",
    });
    app.use(vite.middlewares);
  } else {
    const distDir = path.join(ROOT_DIR, "dist");
    app.use(express.static(distDir));
    app.get("*", (_req, res) => {
      res.sendFile(path.join(distDir, "index.html"));
    });
  }

  app.listen(PORT, "0.0.0.0", () => {
    console.log(`DECA Forensic Workbench listening on http://0.0.0.0:${PORT}`);
  });
}

startServer();
