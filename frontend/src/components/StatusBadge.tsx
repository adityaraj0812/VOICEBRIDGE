import React from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  FileEdit,
  Loader2,
  XCircle,
} from "lucide-react";
import type { ReviewStatus } from "../types";

export const ProcessingStatusBadge: React.FC<{ status: string }> = ({ status }) => {
  switch (status) {
    case "completed":
      return (
        <span className="inline-flex items-center gap-1.5 rounded border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-800">
          <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
          Completed
        </span>
      );
    case "failed":
      return (
        <span className="inline-flex items-center gap-1.5 rounded border border-red-200 bg-red-50 px-2 py-0.5 text-xs font-medium text-red-800">
          <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
          Action Needed
        </span>
      );
    case "chunking":
    case "transcribing":
    case "analyzing":
      return (
        <span className="inline-flex items-center gap-1.5 rounded border border-blue-200 bg-blue-50 px-2 py-0.5 text-xs font-medium text-blue-800">
          <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
          {status.charAt(0).toUpperCase() + status.slice(1)}
        </span>
      );
    default:
      return (
        <span className="inline-flex items-center gap-1.5 rounded border border-slate-200 bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700">
          <Clock className="h-3.5 w-3.5" aria-hidden="true" />
          {status.charAt(0).toUpperCase() + status.slice(1)}
        </span>
      );
  }
};

export const ReviewStatusBadge: React.FC<{ status?: ReviewStatus | string | null }> = ({ status }) => {
  if (status === "reviewed_approved") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-800">
        <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
        Human Reviewed
      </span>
    );
  }
  if (status === "in_review") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded border border-blue-200 bg-blue-50 px-2 py-0.5 text-xs font-medium text-blue-800">
        <FileEdit className="h-3.5 w-3.5" aria-hidden="true" />
        In Review
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 rounded border border-amber-200 bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-900">
      <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
      AI Draft (Unreviewed)
    </span>
  );
};
