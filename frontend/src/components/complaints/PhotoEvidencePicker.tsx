"use client";

import { useEffect, useRef, useState, type ChangeEvent } from "react";
import {
  AlertCircle,
  Camera,
  FolderOpen,
  ImagePlus,
  Loader2,
  Trash2,
  X,
} from "lucide-react";

export interface SelectedPhotoPreview {
  id: string;
  file: File;
  previewUrl: string;
}

const DEFAULT_MAX_BYTES = 5 * 1024 * 1024;
const ALLOWED_IMAGE_MIME_TYPES = new Set(["image/jpeg", "image/png", "image/webp"]);

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

interface PhotoEvidencePickerProps {
  inputId: string;
  title: string;
  subtitle: string;
  photos: SelectedPhotoPreview[];
  maxPhotos?: number;
  maxBytes?: number;
  disabled?: boolean;
  error: string;
  compact?: boolean;
  onAddPhotos: (nextItems: SelectedPhotoPreview[]) => void;
  onRemovePhoto: (id: string) => void;
  onErrorChange: (message: string) => void;
}

export function PhotoEvidencePicker({
  inputId,
  title,
  subtitle,
  photos,
  maxPhotos = 3,
  maxBytes = DEFAULT_MAX_BYTES,
  disabled = false,
  error,
  compact = false,
  onAddPhotos,
  onRemovePhoto,
  onErrorChange,
}: PhotoEvidencePickerProps) {
  const galleryInputRef = useRef<HTMLInputElement | null>(null);
  const cameraInputRef = useRef<HTMLInputElement | null>(null);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  const [cameraModalOpen, setCameraModalOpen] = useState(false);
  const [cameraReady, setCameraReady] = useState(false);
  const [cameraStatus, setCameraStatus] = useState("");
  const [cameraError, setCameraError] = useState("");

  useEffect(() => {
    if (!cameraModalOpen) return;

    let cancelled = false;
    let activeStream: MediaStream | null = null;

    if (
      typeof navigator === "undefined" ||
      !navigator.mediaDevices?.getUserMedia
    ) {
      Promise.resolve().then(() => {
        if (!cancelled) {
          setCameraReady(false);
          setCameraStatus("");
          setCameraError(
            "Direct browser camera requires HTTPS or localhost. Use your smartphone camera or Upload from Gallery instead."
          );
        }
      });
      return () => {
        cancelled = true;
      };
    }

    navigator.mediaDevices
      .getUserMedia({
        video: { facingMode: { ideal: "environment" } },
        audio: false,
      })
      .then((mediaStream) => {
        if (cancelled) {
          mediaStream.getTracks().forEach((t) => t.stop());
          return;
        }
        activeStream = mediaStream;
        if (videoRef.current) {
          videoRef.current.srcObject = mediaStream;
          void videoRef.current.play();
        }
        setCameraError("");
        setCameraStatus("Camera ready. Frame the issue clearly and click Capture Photo.");
        setCameraReady(true);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setCameraReady(false);
        setCameraStatus("");
        const errName =
          err && typeof err === "object" && "name" in err
            ? String((err as { name?: string }).name)
            : "";
        if (errName === "NotAllowedError" || errName === "PermissionDeniedError") {
          setCameraError(
            "Camera permission denied. Allow camera access in your browser site settings, or choose a photo using Device Camera / Gallery."
          );
        } else if (errName === "NotFoundError" || errName === "DevicesNotFoundError") {
          setCameraError(
            "No active camera detected on this device. Use Upload from Gallery or Choose Image File below."
          );
        } else {
          setCameraError(
            "Unable to start live camera preview (browser requires HTTPS on LAN IP). Use your device camera or Upload from Gallery below."
          );
        }
      });

    return () => {
      cancelled = true;
      if (activeStream) {
        activeStream.getTracks().forEach((t) => t.stop());
      }
    };
  }, [cameraModalOpen]);

  function processIncomingFiles(incoming: File[]) {
    onErrorChange("");
    if (incoming.length === 0) return;

    const remainingSlots = maxPhotos - photos.length;
    if (remainingSlots <= 0) {
      onErrorChange(`Maximum ${maxPhotos} photos can be attached per submission.`);
      return;
    }

    const nextItems: SelectedPhotoPreview[] = [];
    for (const file of incoming) {
      if (photos.length + nextItems.length >= maxPhotos) {
        onErrorChange(`Only up to ${maxPhotos} photos are permitted.`);
        break;
      }
      if (!ALLOWED_IMAGE_MIME_TYPES.has(file.type.toLowerCase())) {
        onErrorChange(
          `Unsupported file "${file.name}". Please use JPEG, PNG, or WebP images only.`
        );
        continue;
      }
      if (file.size <= 0) {
        onErrorChange(`Selected file "${file.name}" is empty.`);
        continue;
      }
      if (file.size > maxBytes) {
        onErrorChange(`"${file.name}" exceeds the 5 MB per-image size limit.`);
        continue;
      }
      nextItems.push({
        id: `${Date.now()}-${Math.random().toString(36).slice(2, 9)}`,
        file,
        previewUrl: URL.createObjectURL(file),
      });
    }

    if (nextItems.length > 0) {
      onAddPhotos(nextItems);
    }
  }

  function handleFileInputChange(event: ChangeEvent<HTMLInputElement>) {
    const incoming = Array.from(event.target.files ?? []);
    event.target.value = "";
    processIncomingFiles(incoming);
  }

  function handleTakePhotoClick() {
    onErrorChange("");
    if (photos.length >= maxPhotos || disabled) return;

    const isTouchDevice =
      typeof window !== "undefined" &&
      Boolean(window.matchMedia?.("(pointer: coarse)")?.matches);
    const canUseWebCamera =
      typeof window !== "undefined" &&
      window.isSecureContext &&
      Boolean(navigator.mediaDevices?.getUserMedia);

    // Smartphones (even over plain HTTP LAN) work directly with native capture="environment".
    if (isTouchDevice || !canUseWebCamera) {
      cameraInputRef.current?.click();
      return;
    }

    setCameraReady(false);
    setCameraError("");
    setCameraStatus("Requesting camera permission...");
    setCameraModalOpen(true);
  }

  function handleCaptureSnapshot() {
    const video = videoRef.current;
    const canvas = canvasRef.current;
    if (!video || !canvas || video.videoWidth <= 0 || video.videoHeight <= 0) {
      setCameraError("Camera frame not ready yet. Wait a second and try again.");
      return;
    }

    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const ctx = canvas.getContext("2d");
    if (!ctx) {
      setCameraError("Canvas capture failed in this browser.");
      return;
    }
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    canvas.toBlob(
      (blob) => {
        if (!blob) {
          setCameraError("Could not encode captured photo.");
          return;
        }
        const captured = new File([blob], `campus360-capture-${Date.now()}.jpg`, {
          type: "image/jpeg",
        });
        processIncomingFiles([captured]);
        setCameraModalOpen(false);
      },
      "image/jpeg",
      0.92
    );
  }

  const limitReached = photos.length >= maxPhotos;

  return (
    <div
      className={
        compact
          ? "rounded-lg border border-slate-200 bg-slate-50 p-3"
          : "rounded-xl border border-slate-200 bg-slate-50/70 p-4"
      }
    >
      <div className="flex flex-wrap items-center justify-between gap-2.5">
        <div>
          <p className="text-xs font-semibold text-navy-900">
            {title} ({photos.length}/{maxPhotos})
          </p>
          <p className="text-[11px] text-slate-500">{subtitle}</p>
        </div>

        <input
          ref={galleryInputRef}
          id={inputId}
          type="file"
          accept="image/jpeg,image/png,image/webp"
          multiple
          onChange={handleFileInputChange}
          className="sr-only"
        />
        <input
          ref={cameraInputRef}
          id={`${inputId}-camera`}
          type="file"
          accept="image/jpeg,image/png,image/webp"
          capture="environment"
          onChange={handleFileInputChange}
          className="sr-only"
        />

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={limitReached || disabled}
            onClick={handleTakePhotoClick}
            className={
              compact
                ? "inline-flex h-8 items-center gap-1 rounded border border-blue-200 bg-blue-50 px-2.5 text-[11px] font-semibold text-blue-900 hover:bg-blue-100 disabled:opacity-50"
                : "inline-flex h-9 items-center gap-1.5 rounded-lg border border-blue-200 bg-blue-50 px-3 text-xs font-semibold text-blue-900 hover:bg-blue-100 disabled:opacity-50"
            }
          >
            <Camera className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
            Take Photo
          </button>
          <button
            type="button"
            disabled={limitReached || disabled}
            onClick={() => galleryInputRef.current?.click()}
            className={
              compact
                ? "inline-flex h-8 items-center gap-1 rounded border border-slate-300 bg-white px-2.5 text-[11px] font-semibold text-navy-900 hover:bg-slate-50 disabled:opacity-50"
                : "inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-xs font-semibold text-navy-900 hover:bg-slate-50 disabled:opacity-50"
            }
          >
            <FolderOpen className="h-3.5 w-3.5 text-slate-600" aria-hidden="true" />
            Upload from Gallery
          </button>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="mt-2.5 flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-900"
        >
          <AlertCircle className="h-4 w-4 shrink-0 text-red-700" />
          <span>{error}</span>
        </div>
      )}

      {photos.length > 0 && (
        <div className="mt-3 grid grid-cols-1 gap-2.5 sm:grid-cols-3">
          {photos.map((item) => (
            <div
              key={item.id}
              className="overflow-hidden rounded-lg border border-slate-200 bg-white"
            >
              <div className={compact ? "relative h-16 bg-slate-100" : "relative h-28 bg-slate-100"}>
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={item.previewUrl}
                  alt={item.file.name}
                  className="h-full w-full object-cover"
                />
                <button
                  type="button"
                  onClick={() => onRemovePhoto(item.id)}
                  aria-label={`Remove ${item.file.name}`}
                  className="absolute top-1 right-1 rounded-md bg-navy-950/80 p-1 text-white hover:bg-red-700"
                >
                  <Trash2 className="h-3 w-3" aria-hidden="true" />
                </button>
              </div>
              <div className="px-2 py-1">
                <p className="truncate text-[11px] font-semibold text-navy-900">
                  {item.file.name}
                </p>
                <p className="text-[10px] text-slate-500">{formatFileSize(item.file.size)}</p>
              </div>
            </div>
          ))}
        </div>
      )}

      {cameraModalOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/70 p-4"
          role="dialog"
          aria-modal="true"
          aria-labelledby={`${inputId}-camera-modal-title`}
        >
          <div className="w-full max-w-lg rounded-2xl border border-slate-200 bg-white shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5">
              <div className="flex items-center gap-2">
                <Camera className="h-4 w-4 text-blue-700" aria-hidden="true" />
                <h2
                  id={`${inputId}-camera-modal-title`}
                  className="text-sm font-bold text-navy-900"
                >
                  Live Camera Capture
                </h2>
              </div>
              <button
                type="button"
                onClick={() => setCameraModalOpen(false)}
                aria-label="Close camera capture modal"
                className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="space-y-4 p-5">
              <div className="relative overflow-hidden rounded-xl bg-navy-950">
                <video
                  ref={videoRef}
                  autoPlay
                  muted
                  playsInline
                  className="max-h-72 w-full object-cover"
                />
                {!cameraReady && !cameraError && (
                  <div className="flex items-center justify-center gap-2 py-12 text-xs text-slate-300">
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Starting camera preview...
                  </div>
                )}
              </div>
              <canvas ref={canvasRef} className="hidden" />

              {cameraStatus && (
                <p className="text-xs text-slate-600">{cameraStatus}</p>
              )}

              {cameraError && (
                <div
                  role="alert"
                  className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-950"
                >
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
                  <span>{cameraError}</span>
                </div>
              )}

              <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                <button
                  type="button"
                  onClick={() => {
                    setCameraModalOpen(false);
                    cameraInputRef.current?.click();
                  }}
                  className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-xs font-semibold text-navy-900 hover:bg-slate-50"
                >
                  <ImagePlus className="h-3.5 w-3.5 text-blue-700" />
                  Use Device Picker Instead
                </button>

                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setCameraModalOpen(false)}
                    className="inline-flex h-9 items-center rounded-lg border border-slate-300 bg-white px-3.5 text-xs font-semibold text-navy-900 hover:bg-slate-50"
                  >
                    Cancel
                  </button>
                  <button
                    type="button"
                    disabled={!cameraReady}
                    onClick={handleCaptureSnapshot}
                    className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-blue-700 px-4 text-xs font-semibold text-white hover:bg-blue-800 disabled:opacity-50"
                  >
                    <Camera className="h-3.5 w-3.5" />
                    Capture Photo
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
