"use client";

import { useEffect, useState } from "react";
import { FileImage, Loader2, Maximize2, X } from "lucide-react";

import { fetchProtectedAttachmentBlob } from "@/lib/api/complaints";
import type { ComplaintAttachment } from "@/types/complaint";

interface LoadedImageState {
  url: string | null;
  loading: boolean;
  error: string;
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function ProtectedAttachmentGallery({
  attachments,
}: {
  attachments: ComplaintAttachment[];
}) {
  const [imageMap, setImageMap] = useState<Record<number, LoadedImageState>>({});
  const [previewItem, setPreviewItem] = useState<{
    attachment: ComplaintAttachment;
    url: string;
  } | null>(null);

  useEffect(() => {
    let active = true;
    const createdUrls: string[] = [];

    if (attachments.length === 0) {
      return;
    }

    const initial: Record<number, LoadedImageState> = {};
    for (const item of attachments) {
      initial[item.id] = { url: null, loading: true, error: "" };
    }
    Promise.resolve().then(() => {
      if (active) setImageMap(initial);
    });

    for (const item of attachments) {
      fetchProtectedAttachmentBlob(item.download_url)
        .then(({ blob }) => {
          if (!active) return;
          const objectUrl = URL.createObjectURL(blob);
          createdUrls.push(objectUrl);
          setImageMap((prev) => ({
            ...prev,
            [item.id]: { url: objectUrl, loading: false, error: "" },
          }));
        })
        .catch((err) => {
          if (!active) return;
          setImageMap((prev) => ({
            ...prev,
            [item.id]: {
              url: null,
              loading: false,
              error: err instanceof Error ? err.message : "Failed to load evidence",
            },
          }));
        });
    }

    return () => {
      active = false;
      for (const objectUrl of createdUrls) {
        URL.revokeObjectURL(objectUrl);
      }
    };
  }, [attachments]);

  if (attachments.length === 0) {
    return (
      <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 px-4 py-6 text-center text-xs text-slate-500">
        No photo evidence was attached to this complaint.
      </div>
    );
  }

  return (
    <>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        {attachments.map((item) => {
          const entry = imageMap[item.id];
          return (
            <div
              key={item.id}
              className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-2xs"
            >
              <div className="relative flex h-40 items-center justify-center bg-slate-100">
                {entry?.url ? (
                  <button
                    type="button"
                    onClick={() => setPreviewItem({ attachment: item, url: entry.url! })}
                    className="group relative h-full w-full cursor-pointer overflow-hidden focus:outline-none"
                    aria-label={`View ${item.original_filename}`}
                  >
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={entry.url}
                      alt={item.original_filename}
                      className="h-full w-full object-cover transition-transform duration-150 group-hover:scale-[1.02]"
                    />
                    <span className="absolute right-2 bottom-2 inline-flex items-center gap-1 rounded-md bg-navy-950/80 px-2 py-1 text-[10px] font-semibold text-white">
                      <Maximize2 className="h-3 w-3" aria-hidden="true" />
                      View
                    </span>
                  </button>
                ) : entry?.error ? (
                  <div className="px-3 text-center text-xs text-red-700">
                    {entry.error}
                  </div>
                ) : (
                  <div className="flex flex-col items-center gap-1.5 text-xs text-slate-500">
                    <Loader2 className="h-5 w-5 animate-spin text-blue-700" aria-hidden="true" />
                    <span>Loading photo...</span>
                  </div>
                )}
              </div>
              <div className="border-t border-slate-100 px-3 py-2">
                <p className="flex items-center gap-1.5 truncate text-xs font-semibold text-navy-900">
                  <FileImage className="h-3.5 w-3.5 shrink-0 text-blue-700" aria-hidden="true" />
                  <span className="truncate">{item.original_filename}</span>
                </p>
                <p className="mt-0.5 text-[11px] text-slate-500">
                  {item.mime_type} &bull; {formatBytes(item.file_size)}
                </p>
              </div>
            </div>
          );
        })}
      </div>

      {previewItem && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/80 p-4"
          role="dialog"
          aria-modal="true"
          aria-label={previewItem.attachment.original_filename}
        >
          <div className="relative max-h-[90vh] max-w-3xl overflow-hidden rounded-xl border border-slate-700 bg-white shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
              <div>
                <p className="text-sm font-bold text-navy-900">
                  {previewItem.attachment.original_filename}
                </p>
                <p className="text-xs text-slate-500">
                  {previewItem.attachment.mime_type} &bull;{" "}
                  {formatBytes(previewItem.attachment.file_size)}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setPreviewItem(null)}
                aria-label="Close image preview"
                className="rounded-lg p-1.5 text-slate-600 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="flex max-h-[75vh] items-center justify-center bg-slate-900 p-4">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={previewItem.url}
                alt={previewItem.attachment.original_filename}
                className="max-h-[68vh] w-auto rounded object-contain"
              />
            </div>
          </div>
        </div>
      )}
    </>
  );
}
