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
  | 'sign_in_required'
  | 'forbidden'
  | 'not_found'
  | 'rate_limited'
  | 'unavailable'
  | 'server'
  | 'crash'
  | 'unknown'
  | SignInErrorKind

const SIGN_IN_ERRORS = ['rate_limited', 'cancelled', 'google_failed', 'account_conflict', 'invalid_account'] as const
type SignInErrorCode = (typeof SIGN_IN_ERRORS)[number]
export type SignInErrorKind = `sign_in_${SignInErrorCode}`

export function signInErrorKind(code: string | null): SignInErrorKind | null {
  return SIGN_IN_ERRORS.includes(code as SignInErrorCode) ? `sign_in_${code as SignInErrorCode}` : null
}

type Action = 'retry' | 'reload' | 'sign_in' | 'home'

interface Screen {
  label: string
  title: string
  body: string
  action: Action
  actionLabel?: string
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
  sign_in_required: {
    label: 'Signed out',
    title: 'Sign in to see this',
    body: 'This belongs to an account. Sign in with Google to see yours.',
    action: 'sign_in',
    actionLabel: 'Sign in with Google',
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
  unavailable: {
    label: '503',
    title: 'Temporarily unavailable',
    body: 'Part of WearYourClothes is down for a moment. Try again shortly.',
    action: 'retry',
  },
  server: {
    label: 'Server error',
    title: 'Something went wrong on our end',
    body: 'Try again in a moment.',
    action: 'retry',
  },
  crash: {
    label: 'Unexpected error',
    title: 'This page stopped working',
    body: 'Try reloading to fix it.',
    action: 'reload',
  },
  unknown: {
    label: 'Error',
    title: 'Something went wrong',
    body: 'Try again in a moment.',
    action: 'retry',
  },
  sign_in_rate_limited: {
    label: 'Too many sign-in attempts',
    title: 'Slow down for a minute',
    body: 'There have been a lot of sign-in attempts from your network. Wait a minute, then try again.',
    action: 'sign_in',
    actionLabel: 'Try signing in again',
  },
  sign_in_cancelled: {
    label: 'Sign-in cancelled',
    title: 'You didn’t finish signing in',
    body: 'Google sign-in was cancelled before it finished. Nothing was changed.',
    action: 'sign_in',
    actionLabel: 'Sign in with Google',
  },
  sign_in_google_failed: {
    label: 'Sign-in failed',
    title: 'Google sign-in didn’t go through',
    body: 'The sign-in link may have expired, or the request was opened in another tab. Try again.',
    action: 'sign_in',
    actionLabel: 'Try signing in again',
  },
  sign_in_account_conflict: {
    label: 'Account conflict',
    title: 'This email is linked to another account',
    body: 'Your Google email already belongs to a different WearYourClothes account. Sign in with the Google account you used originally.',
    action: 'sign_in',
    actionLabel: 'Use a different Google account',
  },
  sign_in_invalid_account: {
    label: 'Account not supported',
    title: 'We couldn’t use this Google account',
    body: 'WearYourClothes needs a Google account with a verified email address. Verify your email with Google, or use another account.',
    action: 'sign_in',
    actionLabel: 'Use a different Google account',
  },
}

export function signInErrorScreen(kind: SignInErrorKind): Screen {
  return SCREENS[kind]
}

function errorKind(error: unknown): ErrorKind {
  if (!(error instanceof ApiError)) {
    return error instanceof TypeError ? 'offline' : 'unknown'
  }
  if (error.status === 401) return 'signed_out'
  if (error.status === 403) return 'forbidden'
  if (error.status === 404) return 'not_found'
  if (error.status === 429) return 'rate_limited'
  if (error.status === 503) return 'unavailable'
  if (error.status >= 500) return 'server'
  return 'unknown'
}

function HomeLink({ to, label }: { to: string; label: string }) {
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
  error?: unknown
  kind?: ErrorKind
  back?: { to: string; label: string }
  fullScreen?: boolean
}

export function ErrorScreen({ error, kind = errorKind(error), back, fullScreen = false }: ErrorScreenProps) {
  const screen = SCREENS[kind]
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
        {screen.action === 'sign_in' && (
          <a className={button} href={GOOGLE_LOGIN_URL}>{screen.actionLabel ?? 'Sign in again'}</a>
        )}
        {screen.action === 'home' && <HomeLink to={back?.to ?? '/calendar'} label={back?.label ?? 'Go to your calendar'} />}
        {screen.action !== 'home' && screen.action !== 'sign_in' && back && (
          <Link className={buttonSecondary} to={back.to}>{back.label}</Link>
        )}
      </div>
    </section>
  )
}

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
