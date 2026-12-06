import { useEffect, useRef } from 'react'
import * as THREE from 'three'

const DURATION = 12

function seeded(seed: number) {
  return () => {
    seed |= 0
    seed = (seed + 0x6d2b79f5) | 0
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

export default function RevisionScene() {
  const host = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const element = host.current
    if (!element) return
    const probe = document.createElement('canvas')
    const context = probe.getContext('webgl2', { alpha: true, antialias: true })
    if (!context) {
      element.classList.add('scene-fallback')
      element.innerHTML = '<svg viewBox="0 0 600 600" aria-hidden="true"><g fill="none" stroke-width="3"><ellipse cx="300" cy="300" rx="190" ry="250" stroke="#293442" transform="rotate(35 300 300)"/><ellipse cx="300" cy="300" rx="190" ry="250" stroke="#79c8ff" transform="rotate(-35 300 300)"/><circle cx="300" cy="300" r="78" stroke="#72e0b1"/></g></svg>'
      ;(window as unknown as { __seek: (t: number) => void }).__seek = () => undefined
      ;(window as unknown as { __SCENE_READY__: boolean }).__SCENE_READY__ = true
      return () => { element.innerHTML = '' }
    }
    const scene = new THREE.Scene()
    scene.fog = new THREE.FogExp2('#080b10', 0.055)
    const camera = new THREE.PerspectiveCamera(35, 1, 0.1, 100)
    camera.position.set(0, 3.2, 12)
    camera.lookAt(0, 0.25, 0)
    const renderer = new THREE.WebGLRenderer({ canvas: probe, context, antialias: true, alpha: true, powerPreference: 'high-performance' })
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.75))
    renderer.outputColorSpace = THREE.SRGBColorSpace
    renderer.toneMapping = THREE.ACESFilmicToneMapping
    renderer.toneMappingExposure = 1.15
    element.appendChild(renderer.domElement)

    const root = new THREE.Group()
    root.rotation.x = -0.12
    scene.add(root)
    scene.add(new THREE.HemisphereLight('#b9dfff', '#10131c', 2.4))
    const key = new THREE.DirectionalLight('#ffffff', 5)
    key.position.set(-4, 7, 6)
    scene.add(key)
    const mint = new THREE.PointLight('#72e0b1', 28, 12)
    mint.position.set(3, 1, 2)
    scene.add(mint)
    const coral = new THREE.PointLight('#ff7279', 20, 9)
    coral.position.set(-3, -0.5, 2)
    scene.add(coral)

    const baseMaterial = new THREE.MeshPhysicalMaterial({ color: '#293442', metalness: 0.72, roughness: 0.25, clearcoat: 1 })
    const currentMaterial = new THREE.MeshPhysicalMaterial({ color: '#79c8ff', emissive: '#173d55', metalness: 0.55, roughness: 0.2, clearcoat: 1 })
    const failureMaterial = new THREE.MeshPhysicalMaterial({ color: '#ff7279', emissive: '#7d1820', emissiveIntensity: 1.5, metalness: 0.3, roughness: 0.25 })

    const makePath = (phase: number, material: THREE.Material) => {
      const points = Array.from({ length: 96 }, (_, index) => {
        const t = index / 95
        const angle = t * Math.PI * 2.4 + phase
        const radius = 2.25 + 0.35 * Math.sin(t * Math.PI * 3 + phase)
        return new THREE.Vector3(Math.cos(angle) * radius, (t - 0.5) * 4.8, Math.sin(angle) * radius)
      })
      const curve = new THREE.CatmullRomCurve3(points)
      const tube = new THREE.Mesh(new THREE.TubeGeometry(curve, 160, 0.085, 10, false), material)
      root.add(tube)
      return curve
    }
    const baseCurve = makePath(0, baseMaterial)
    const currentCurve = makePath(Math.PI * 0.85, currentMaterial)

    const beadGeometry = new THREE.IcosahedronGeometry(0.13, 1)
    const beadMaterial = new THREE.MeshStandardMaterial({ color: '#a6b4c5', metalness: 0.6, roughness: 0.3 })
    const beads = new THREE.InstancedMesh(beadGeometry, beadMaterial, 48)
    const matrix = new THREE.Matrix4()
    const random = seeded(42)
    for (let i = 0; i < 48; i += 1) {
      const curve = i % 2 ? baseCurve : currentCurve
      const point = curve.getPoint(i / 47)
      const scale = 0.45 + random() * 0.8
      matrix.compose(point, new THREE.Quaternion(), new THREE.Vector3(scale, scale, scale))
      beads.setMatrixAt(i, matrix)
    }
    root.add(beads)

    const core = new THREE.Mesh(
      new THREE.IcosahedronGeometry(0.92, 2),
      new THREE.MeshPhysicalMaterial({ color: '#101a25', metalness: 0.15, roughness: 0.08, transmission: 0.5, thickness: 1.5, clearcoat: 1 })
    )
    root.add(core)
    const coreWire = new THREE.Mesh(new THREE.IcosahedronGeometry(1.06, 1), new THREE.MeshBasicMaterial({ color: '#72e0b1', wireframe: true, transparent: true, opacity: 0.28 }))
    root.add(coreWire)

    const failure = new THREE.Mesh(new THREE.OctahedronGeometry(0.25, 0), failureMaterial)
    failure.position.copy(currentCurve.getPoint(0.67))
    root.add(failure)

    const ringMaterial = new THREE.MeshBasicMaterial({ color: '#344352', transparent: true, opacity: 0.48 })
    const rings = [3.2, 3.65].map((radius, index) => {
      const ring = new THREE.Mesh(new THREE.TorusGeometry(radius, 0.012, 6, 180), ringMaterial)
      ring.rotation.x = Math.PI / 2 + (index ? 0.22 : -0.18)
      root.add(ring)
      return ring
    })

    const ground = new THREE.Mesh(new THREE.CircleGeometry(30, 96), new THREE.MeshStandardMaterial({ color: '#080b10', roughness: 1, transparent: true, opacity: 0.7 }))
    ground.rotation.x = -Math.PI / 2
    ground.position.y = -3.15
    scene.add(ground)
    const shadow = new THREE.Mesh(new THREE.CircleGeometry(3.4, 64), new THREE.MeshBasicMaterial({ color: '#000000', transparent: true, opacity: 0.35, depthWrite: false }))
    shadow.rotation.x = -Math.PI / 2
    shadow.position.y = -3.12
    scene.add(shadow)

    const parameters = new URLSearchParams(window.location.search)
    const capture = parameters.has('capture') || parameters.has('t')
    const initialTime = Number(parameters.get('t') || 0)
    let pointerX = 0
    let pointerY = 0
    let time = Number.isFinite(initialTime) ? initialTime : 0
    let frame = 0
    const clock = new THREE.Clock()
    const render = () => {
      root.rotation.y = time * Math.PI * 2 / DURATION + pointerX * 0.18
      root.rotation.x = -0.12 + pointerY * 0.08
      core.rotation.y = -time * Math.PI * 2 / DURATION
      coreWire.rotation.x = time * Math.PI * 2 / DURATION
      failure.rotation.y = time * Math.PI * 4 / DURATION
      const pulse = 1 + Math.sin(time * Math.PI * 4 / DURATION) * 0.16
      failure.scale.setScalar(pulse)
      rings[0].rotation.z = time * Math.PI * 2 / DURATION
      rings[1].rotation.z = -time * Math.PI * 2 / DURATION
      renderer.render(scene, camera)
    }
    const resize = () => {
      const width = element.clientWidth
      const height = element.clientHeight
      renderer.setSize(width, height, false)
      camera.aspect = width / Math.max(height, 1)
      camera.updateProjectionMatrix()
      render()
    }
    const observer = new ResizeObserver(resize)
    observer.observe(element)
    const move = (event: PointerEvent) => {
      const rect = element.getBoundingClientRect()
      pointerX = ((event.clientX - rect.left) / rect.width - 0.5) * 2
      pointerY = ((event.clientY - rect.top) / rect.height - 0.5) * 2
    }
    element.addEventListener('pointermove', move)
    const animate = () => {
      time = (time + Math.min(clock.getDelta(), 0.05)) % DURATION
      render()
      frame = requestAnimationFrame(animate)
    }
    ;(window as unknown as { __seek: (t: number) => void }).__seek = (t: number) => {
      time = ((t % DURATION) + DURATION) % DURATION
      render()
    }
    resize()
    if (capture) render()
    else frame = requestAnimationFrame(animate)
    ;(window as unknown as { __SCENE_READY__: boolean }).__SCENE_READY__ = true
    return () => {
      cancelAnimationFrame(frame)
      observer.disconnect()
      element.removeEventListener('pointermove', move)
      scene.traverse(object => {
        if (object instanceof THREE.Mesh) {
          object.geometry.dispose()
          const materials = Array.isArray(object.material) ? object.material : [object.material]
          materials.forEach(material => material.dispose())
        }
      })
      renderer.dispose()
      renderer.domElement.remove()
    }
  }, [])

  return <div className="revision-scene" ref={host} aria-label="Interactive 3D sculpture of two code revisions diverging" />
}
