import { Component } from 'react'
import type { ErrorInfo, ReactNode } from 'react'

interface Props {
  children: ReactNode
  /** What to render after a crash. `null` hides the section (used around offers). */
  fallback?: ReactNode
  label?: string
}

/** Contains a render error to one section so the rest of the page, and checkout, keep working. */
export class ErrorBoundary extends Component<Props, { failed: boolean }> {
  state = { failed: false }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error(`[${this.props.label ?? 'section'}]`, error, info.componentStack)
  }

  render() {
    if (!this.state.failed) return this.props.children
    if (this.props.fallback !== undefined) return this.props.fallback
    return (
      <div role="alert" className="mx-auto max-w-xl p-8 text-center text-ink">
        <h2 className="text-lg font-semibold">Something went wrong on this page</h2>
        <p className="mt-2 text-ink-muted">Your cart and order are safe.</p>
        <button
          type="button"
          className="mt-4 rounded-lg bg-brand px-4 py-2 text-white"
          onClick={() => this.setState({ failed: false })}
        >
          Try again
        </button>
      </div>
    )
  }
}
