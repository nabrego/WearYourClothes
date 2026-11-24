import { useQueryClient } from '@tanstack/react-query'
import { Component } from 'react'
import type { ErrorInfo, ReactNode } from 'react'
import { Link, useInRouterContext } from 'react-router-dom'
import { ApiError, GOOGLE_LOGIN_URL } from '../lib/api'
import { cn } from '../lib/cn'
import { button, buttonSecondary } from './ui'

export type ErrorKind =
  | 'offline'
  | 'signed_out'
  | 'forbidden'
  | 'not_found'
  | 'rate_limited'
  | 'server'
  | 'crash'
  | 'unknown'

type Action = 'retry' | 'reload' | 'sign_in' | 'home'

interface Screen {
  label: string
  title: string
  body: string
  action: Action
}

const SCREENS: Record<ErrorKind, Screen> = {
  offline: {
    label: 'Connection problem',
    title: "Can't reach WearYourClothes",
    body: 'Check your internet connection. If it is working, the server may be down for a moment.',
    action: 'retry',
  },
  signed_out: {
    label: '401',
    title: 'Your session has ended',
    body: 'Sign in again to pick up where you left off.',
    action: 'sign_in',
  },
  forbidden: {
    label: '403',
    title: "You don't have access to this",
    body: 'This belongs to another account, or you are signed in as someone else.',
    action: 'home',
  },
  not_found: {
    label: '404',
    title: 'Page not found',
    body: 'It may have been deleted, or the link is wrong.',
    action: 'home',
  },
  rate_limited: {
    label: '429',
    title: 'Too many requests',
    body: 'Wait a minute, then try again.',
    action: 'retry',
  },
  server: {
    label: 'Server error',
    title: 'Something went wrong on our end',
    body: 'This is not something you did. Try again in a moment.',
    action: 'retry',
  },
  crash: {
    label: 'Unexpected error',
    title: 'This page stopped working',
    body: 'Reloading usually fixes it.',
    action: 'reload',
  },
  unknown: {
    label: 'Error',
    title: 'Something went wrong',
    body: 'Try again in a moment.',
    action: 'retry',
  },
}

function errorKind(error: unknown): ErrorKind {
  if (!(error instanceof ApiError)) {
    // fetch rejects with a TypeError when the server can't be reached at all.
    return error instanceof TypeError ? 'offline' : 'unknown'
  }
  if (error.status === 401) return 'signed_out'
  if (error.status === 403) return 'forbidden'
  if (error.status === 404) return 'not_found'
  if (error.status === 429) return 'rate_limited'
  if (error.status >= 500) return 'server'
  return 'unknown'
}

function HomeLink({ to, label }: { to: string; label: string }) {
  // The sign-in check renders outside the router, where only a plain link works.
  const inRouter = useInRouterContext()
  return inRouter
    ? <Link className={button} to={to}>{label}</Link>
    : <a className={button} href={to}>{label}</a>
}

function RetryButton() {
  const queryClient = useQueryClient()
  return (
    <button type="button" className={button} onClick={() => queryClient.refetchQueries({ type: 'active' })}>
      Try again
    </button>
  )
}

interface ErrorScreenProps {
  /** Pick the screen from a thrown error, or name it with `kind`. */
  error?: unknown
  kind?: ErrorKind
  /** Where the main way out leads, when not the calendar. */
  back?: { to: string; label: string }
  /** Centre on an empty page, for errors outside the app shell. */
  fullScreen?: boolean
}

export function ErrorScreen({ error, kind = errorKind(error), back, fullScreen = false }: ErrorScreenProps) {
  const screen = SCREENS[kind]
  // A 400 or 422 usually carries a message that says exactly what was wrong.
  const detail = kind === 'unknown' && error instanceof ApiError ? error.message : null

  return (
    <section
      role="alert"
      className={cn('max-w-[34rem] py-10', fullScreen && 'mx-auto flex min-h-dvh flex-col justify-center px-6')}
    >
      <p className="mt-0 text-[0.9rem] tracking-[0.08em] text-mid uppercase">{screen.label}</p>
      <h1 className="mt-2 after:mt-5 after:block after:h-px after:w-14 after:bg-mid after:content-['']">
        {screen.title}
      </h1>
      <p className="mt-5 text-mid">{screen.body}</p>
      {detail && <p className="text-mid">{detail}</p>}
      <div className="mt-8 flex flex-wrap gap-3">
        {screen.action === 'retry' && <RetryButton />}
        {screen.action === 'reload' && (
          <button type="button" className={button} onClick={() => window.location.reload()}>Reload page</button>
        )}
        {screen.action === 'sign_in' && <a className={button} href={GOOGLE_LOGIN_URL}>Sign in again</a>}
        {screen.action === 'home' && <HomeLink to={back?.to ?? '/'} label={back?.label ?? 'Go to your calendar'} />}
        {screen.action !== 'home' && screen.action !== 'sign_in' && back && (
          <Link className={buttonSecondary} to={back.to}>{back.label}</Link>
        )}
      </div>
    </section>
  )
}

/** Shows the crash screen instead of a blank page when rendering throws. */
export class ErrorBoundary extends Component<{ children: ReactNode; fullScreen?: boolean }, { crashed: boolean }> {
  state = { crashed: false }

  static getDerivedStateFromError() {
    return { crashed: true }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error(error, info.componentStack)
  }

  render() {
    if (this.state.crashed) return <ErrorScreen kind="crash" fullScreen={this.props.fullScreen} />
    return this.props.children
  }
}
