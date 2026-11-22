import { AsciiClothingLoader } from '../../../components/AsciiClothingLoader'
import { GOOGLE_LOGIN_URL } from '../../../lib/api'
import { cn } from '../../../lib/cn'
import { button } from '../../../components/ui'

function GoogleLogo() {
  return (
    <svg className="size-5 flex-none rounded-full bg-white p-0.5" viewBox="0 0 48 48" aria-hidden="true">
      <path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z" />
      <path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z" />
      <path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z" />
      <path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z" />
    </svg>
  )
}

export function SignInPage() {
  return (
    <main className="mx-auto grid min-h-dvh max-w-[1120px] grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)] items-center gap-12 px-6 py-12 max-md:grid-cols-1 max-md:content-center max-md:gap-8">
      <div>
        <h1 className="text-[clamp(2.25rem,5.6vw,4.5rem)] leading-[1.05] tracking-[-0.02em] after:mt-7 after:block after:h-px after:w-18 after:bg-mid after:content-['']">Wear<wbr />Your<wbr />Clothes</h1>
        <p className="mt-6 max-w-[30ch] text-[clamp(1.15rem,2.2vw,1.4rem)] leading-[1.45] text-mid">Log what you wear, see what you actually use, and pack from clothes you own.</p>
        <a
          className={cn(button, 'mt-10 inline-flex items-center gap-3 py-2.75 pr-6 pl-4.75 font-medium transition-colors hover:border-white hover:bg-white')}
          href={GOOGLE_LOGIN_URL}>
          <GoogleLogo />
          Sign in with Google
        </a>
      </div>
      {/* Decorative, so hidden from screen readers (the loader announces itself as a status). */}
      <div className="w-full max-w-[360px] justify-self-end max-md:-order-1 max-md:max-w-[200px] max-md:justify-self-start" aria-hidden="true">
        <AsciiClothingLoader size={360} />
      </div>
    </main>
  )
}
