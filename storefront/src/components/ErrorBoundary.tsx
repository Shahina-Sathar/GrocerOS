/**
 * Catches a render-time crash and shows something, instead of nothing.
 *
 * React unmounts the entire tree when a render throws, so without this one bad
 * value anywhere in the app leaves the shopper on a blank white page with no
 * hint that anything is wrong and no way to recover. That is how a wrong API
 * base URL took the whole storefront down: a string reached `.find()`, and the
 * shop simply vanished.
 *
 * A shopper cannot act on a stack trace, so they get a reload button. The
 * details go to the console for whoever is debugging it.
 */
import { Component, type ErrorInfo, type ReactNode } from "react";
import { RefreshCw } from "lucide-react";

interface Props {
  children: ReactNode;
}

interface State {
  error: Error | null;
}

export class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  componentDidCatch(error: Error, info: ErrorInfo): void {
    console.error("Storefront crashed:", error, info.componentStack);
  }

  render(): ReactNode {
    const { error } = this.state;
    if (!error) return this.props.children;

    return (
      <div className="page flex min-h-[70vh] max-w-md flex-col items-center justify-center py-16 text-center">
        <h1 className="font-display text-2xl font-semibold text-slate-900">
          Something went wrong
        </h1>
        <p className="mt-2 text-sm text-slate-600">
          Sorry — the shop didn't load properly. Reloading usually fixes it.
        </p>
        <button
          type="button"
          onClick={() => window.location.reload()}
          className="btn-primary mt-6"
        >
          <RefreshCw className="h-4 w-4" aria-hidden /> Reload the shop
        </button>
        <p className="mt-6 text-xs text-slate-400">
          Still stuck? Call the store and we'll take your order over the phone.
        </p>
      </div>
    );
  }
}
