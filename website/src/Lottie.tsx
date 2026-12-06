import { useEffect, useRef } from 'react'
import lottie, { type AnimationItem } from 'lottie-web'

export default function Lottie({ path, label, className = '' }: { path: string; label: string; className?: string }) {
  const host = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!host.current) return
    let animation: AnimationItem | undefined
    let active = true
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    fetch(path)
      .then(response => {
        if (!response.ok) throw new Error(`Animation failed to load: ${response.status}`)
        return response.json()
      })
      .then(data => {
        if (!active || !host.current) return
        animation = lottie.loadAnimation({
          container: host.current,
          renderer: 'svg',
          loop: !reduced,
          autoplay: !reduced,
          animationData: data,
          rendererSettings: { preserveAspectRatio: 'xMidYMid meet' },
        })
      })
      .catch(() => host.current?.classList.add('motion-fallback'))
    return () => {
      active = false
      animation?.destroy()
    }
  }, [path])
  return <div className={`lottie ${className}`} ref={host} role="img" aria-label={label} />
}
