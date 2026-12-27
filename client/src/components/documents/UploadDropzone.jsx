import { FileUp, UploadCloud } from "lucide-react";
import { useRef, useState } from "react";
import { useDispatch, useSelector } from "react-redux";
import { cn } from "@/lib/cn";
import {
  clearDocumentsError,
  uploadDocument,
} from "@/store/slices/documentsSlice";

const MAX_BYTES = 15 * 1024 * 1024;

export function UploadDropzone({ onSuccess }) {
  const dispatch = useDispatch();
  const inputRef = useRef(null);
  const { uploading, error } = useSelector((state) => state.documents);
  const [dragging, setDragging] = useState(false);
  const [uploadPercent, setUploadPercent] = useState(0);
  const [localError, setLocalError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");

  const handleFile = async (file) => {
    if (!file) return;
    setLocalError("");
    setSuccessMsg("");
    dispatch(clearDocumentsError());

    const lower = file.name.toLowerCase();
    if (!lower.endsWith(".pdf") && !lower.endsWith(".docx")) {
      setLocalError("Only .pdf and .docx files are supported.");
      return;
    }
    if (file.size > MAX_BYTES) {
      setLocalError("File exceeds the 15 MB upload limit.");
      return;
    }

    setUploadPercent(0);
    const result = await dispatch(
      uploadDocument({
        file,
        onProgress: (pct) => setUploadPercent(pct),
      }),
    );

    if (uploadDocument.fulfilled.match(result)) {
      setSuccessMsg(
        `Uploaded "${result.payload.document.filename}" (Task ${result.payload.task.status}).`,
      );
      setUploadPercent(0);
      if (inputRef.current) inputRef.current.value = "";
      onSuccess?.(result.payload);
    }
  };

  return (
    <div className="space-y-3">
      <div
        role="button"
        tabIndex={0}
        onClick={() => inputRef.current?.click()}
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === " ") inputRef.current?.click();
        }}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          handleFile(e.dataTransfer.files?.[0]);
        }}
        className={cn(
          "flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-8 text-center transition",
          dragging
            ? "border-accent bg-blue-50/70"
            : "border-slate-300 bg-canvas hover:border-blue-400 hover:bg-blue-50/30",
        )}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
          className="hidden"
          onChange={(e) => handleFile(e.target.files?.[0])}
        />

        <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-blue-50 text-accent">
          {uploading ? (
            <FileUp className="h-5 w-5 animate-bounce" />
          ) : (
            <UploadCloud className="h-5 w-5" />
          )}
        </div>

        <p className="mt-3 text-base font-semibold text-ink">
          {uploading
            ? `Uploading document... ${uploadPercent}%`
            : "Drop a PDF or DOCX contract here"}
        </p>
        <p className="mt-1 text-sm text-ink-muted">
          Or click to browse · Max 15 MB · Stored privately for your
          organization
        </p>

        {uploading ? (
          <div className="mt-4 h-1.5 w-full max-w-xs overflow-hidden rounded-full bg-slate-200">
            <div
              className="h-full bg-accent transition-all"
              style={{ width: `${uploadPercent}%` }}
            />
          </div>
        ) : null}
      </div>

      {localError || error ? (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm font-medium text-rose-700">
          {localError || error}
        </div>
      ) : null}

      {successMsg ? (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-sm font-medium text-emerald-700">
          {successMsg}
        </div>
      ) : null}

      <div className="flex flex-wrap items-center gap-2 pt-1 text-xs text-ink-muted">
        <span className="font-semibold text-ink">Quick Sample Contracts:</span>
        {[
          {
            label: "Acme MSA v1.pdf",
            file: "/samples/acme_master_services_agreement.pdf",
            name: "acme_master_services_agreement.pdf",
          },
          {
            label: "Acme MSA v2.pdf",
            file: "/samples/acme_master_services_agreement_v2.pdf",
            name: "acme_master_services_agreement_v2.pdf",
          },
        ].map((sample) => (
          <button
            key={sample.name}
            type="button"
            disabled={uploading}
            onClick={async () => {
              const res = await fetch(sample.file);
              const blob = await res.blob();
              await handleFile(
                new File([blob], sample.name, { type: "application/pdf" }),
              );
            }}
            className="cursor-pointer rounded-md border border-slate-200 bg-surface px-2.5 py-1 font-mono text-[11px] font-medium text-ink transition hover:border-accent hover:text-accent disabled:opacity-50"
          >
            + {sample.label}
          </button>
        ))}
      </div>
    </div>
  );
}
