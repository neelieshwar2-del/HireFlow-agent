import React, { useEffect, useState } from "react";
import { History, Loader2, RefreshCw, Trash2 } from "lucide-react";
import { deleteHistoryItem, getHistory } from "../api/client";
import Badge from "../components/Badge";
import ErrorAlert from "../components/ErrorAlert";
import JsonDrawer from "../components/JsonDrawer";

export default function HistoryPage() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadHistory = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await getHistory();
      setItems(Array.isArray(data) ? data : []);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadHistory();
  }, []);

  const handleDelete = async (id) => {
    try {
      await deleteHistoryItem(id);
      setItems((prev) => prev.filter((item) => item.id !== id));
    } catch (err) {
      setError(err);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-white flex items-center gap-2">
            <History className="h-5 w-5 text-sky-400" />
            My Analysis History
          </h2>
          <p className="text-sm text-slate-400 mt-1">
            Private recruitment analyses scoped exclusively to your authenticated account.
          </p>
        </div>
        <button
          type="button"
          onClick={loadHistory}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-semibold text-slate-200"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </button>
      </div>

      <ErrorAlert error={error} onRetry={loadHistory} />

      {loading ? (
        <div className="flex items-center gap-2 text-sm text-slate-400 py-8">
          <Loader2 className="h-4 w-4 animate-spin" />
          Loading your private history...
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-8 text-center text-sm text-slate-400">
          No saved analyses yet. Run any agent or pipeline to save results to your private history.
        </div>
      ) : (
        <div className="space-y-4">
          {items.map((item) => (
            <div
              key={item.id}
              className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4 space-y-3"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <Badge variant="info">{item.agent_type}</Badge>
                  <span className="font-bold text-sm text-white">
                    {item.title || "Untitled Analysis"}
                  </span>
                </div>
                <div className="flex items-center gap-3">
                  <span className="text-xs text-slate-500">
                    {item.created_at ? new Date(item.created_at).toLocaleString() : ""}
                  </span>
                  <button
                    type="button"
                    onClick={() => handleDelete(item.id)}
                    className="p-1.5 rounded-lg text-slate-400 hover:text-rose-400 hover:bg-slate-800"
                    title="Delete record"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
              {item.input_summary && (
                <p className="text-xs text-slate-400 truncate">{item.input_summary}</p>
              )}
              <JsonDrawer data={item.result_json} title="View Saved Result JSON" />
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
