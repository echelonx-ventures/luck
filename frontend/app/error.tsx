"use client";

export default function Error({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <div className="flex min-h-[60vh] flex-col items-center justify-center px-4 text-center">
      <div className="mb-4 text-6xl">⚠️</div>
      <h1 className="text-4xl font-bold text-gray-900 mb-2">Something went wrong</h1>
      <p className="text-gray-500 mb-2 max-w-md">
        {error.message || "An unexpected error occurred."}
      </p>
      <p className="text-xs text-gray-400 mb-8">
        {error.digest ? `Error ID: ${error.digest}` : ""}
      </p>
      <button
        onClick={reset}
        className="rounded-lg bg-indigo-600 px-6 py-3 text-sm font-semibold text-white hover:bg-indigo-700 transition-colors"
      >
        Try Again
      </button>
    </div>
  );
}