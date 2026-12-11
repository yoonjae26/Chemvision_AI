import { OrbitControls } from '@react-three/drei'
import { Canvas, useFrame } from '@react-three/fiber'
import { useLayoutEffect, useMemo, useRef, type ReactElement } from 'react'
import * as THREE from 'three'

export type AtomMode = 'bohr' | 'shell' | 'orbital'
export type Highlight = 'proton' | 'neutron' | 'electron' | null

interface Props {
  protons: number
  neutrons: number
  shells: number[]
  configFull: string
  mode: AtomMode
  highlight: Highlight
  animate?: boolean
}

const PROTON = new THREE.Color('#ef4444')
const NEUTRON = new THREE.Color('#94a3b8')
const ELECTRON = '#22d3ee'

/** Deterministic close packing of nucleons inside a sphere (golden-angle spiral by layer). */
function nucleonPositions(n: number): THREE.Vector3[] {
  const pts: THREE.Vector3[] = []
  const r0 = 0.16
  if (n === 1) return [new THREE.Vector3()]
  const R = r0 * Math.cbrt(n) * 1.25
  const golden = Math.PI * (3 - Math.sqrt(5))
  for (let i = 0; i < n; i++) {
    const frac = (i + 0.5) / n
    const r = R * Math.cbrt(frac)
    const y = 1 - 2 * ((i * 0.618034) % 1)
    const rad = Math.sqrt(1 - y * y)
    const th = golden * i
    pts.push(new THREE.Vector3(Math.cos(th) * rad * r, y * r, Math.sin(th) * rad * r))
  }
  return pts
}

function Nucleus({ protons, neutrons, highlight }: { protons: number; neutrons: number; highlight: Highlight }) {
  const ref = useRef<THREE.InstancedMesh>(null)
  const total = protons + neutrons
  // interleave so protons and neutrons are mixed
  const kinds = useMemo(() => {
    const k: ('p' | 'n')[] = []
    let p = protons, nn = neutrons
    while (p || nn) {
      if (p && (p / (p + nn) >= 0.5 || !nn)) { k.push('p'); p-- } else { k.push('n'); nn-- }
    }
    return k
  }, [protons, neutrons])
  useLayoutEffect(() => {
    const mesh = ref.current
    if (!mesh) return
    const pos = nucleonPositions(total)
    const m = new THREE.Matrix4()
    pos.forEach((p, i) => {
      m.makeTranslation(p.x, p.y, p.z)
      mesh.setMatrixAt(i, m)
      const isP = kinds[i] === 'p'
      const c = (isP ? PROTON : NEUTRON).clone()
      const dim = highlight && highlight !== (isP ? 'proton' : 'neutron')
      if (dim) c.multiplyScalar(0.18)
      mesh.setColorAt(i, c)
    })
    mesh.instanceMatrix.needsUpdate = true
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true
  }, [total, kinds, highlight])
  return (
    <instancedMesh key={total} ref={ref} args={[undefined, undefined, total]}>
      <sphereGeometry args={[0.15, 16, 16]} />
      <meshStandardMaterial roughness={0.4} />
    </instancedMesh>
  )
}

function ShellElectrons({ count, radius, tilt, speed, mode, dim }: {
  count: number; radius: number; tilt: number; speed: number; mode: AtomMode; dim: boolean
}) {
  const group = useRef<THREE.Group>(null)
  useFrame((_, dt) => { if (group.current && mode === 'bohr') group.current.rotation.z += dt * speed })
  const ring = useMemo(() => {
    const pts = Array.from({ length: 129 }, (_, i) => {
      const a = (i / 128) * Math.PI * 2
      return new THREE.Vector3(Math.cos(a) * radius, Math.sin(a) * radius, 0)
    })
    return new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts),
      new THREE.LineBasicMaterial({ color: '#334155', transparent: true, opacity: 0.9 }))
  }, [radius])
  return (
    <group rotation={[mode === 'shell' ? 0 : tilt, mode === 'shell' ? 0 : tilt * 0.6, 0]}>
      <primitive object={ring} />
      <group ref={group}>
        {Array.from({ length: count }, (_, i) => {
          const a = (i / count) * Math.PI * 2
          return (
            <mesh key={i} position={[Math.cos(a) * radius, Math.sin(a) * radius, 0]}>
              <sphereGeometry args={[0.11, 12, 12]} />
              <meshStandardMaterial color={ELECTRON} emissive={ELECTRON} emissiveIntensity={dim ? 0.05 : 0.8} transparent opacity={dim ? 0.2 : 1} />
            </mesh>
          )
        })}
      </group>
    </group>
  )
}

/** Qualitative boundary-surface shapes for occupied s and p subshells. */
function Orbitals({ configFull }: { configFull: string }) {
  const subs = configFull.split(/\s+/).map((s) => s.match(/^(\d)([spdf])(\d+)$/)).filter(Boolean) as RegExpMatchArray[]
  const items: ReactElement[] = []
  subs.forEach((m, idx) => {
    const n = Number(m[1]), l = m[2], e = Number(m[3])
    const size = 0.7 + n * 0.75
    if (l === 's') {
      items.push(
        <mesh key={`s${idx}`}>
          <sphereGeometry args={[size * 0.75, 32, 32]} />
          <meshStandardMaterial color={n === 1 ? '#38bdf8' : n === 2 ? '#818cf8' : '#c084fc'} transparent opacity={0.12 + e * 0.04} depthWrite={false} />
        </mesh>,
      )
    } else if (l === 'p') {
      const filled = Math.min(3, e) // Hund's rule: electrons occupy separate p orbitals first
      const axes: [number, number, number][] = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
      const colors = ['#f97316', '#22c55e', '#eab308']
      for (let k = 0; k < filled; k++) {
        const [x, y, z] = axes[k]
        for (const sgn of [1, -1]) {
          items.push(
            <mesh key={`p${idx}-${k}-${sgn}`} position={[x * size * 0.62 * sgn, y * size * 0.62 * sgn, z * size * 0.62 * sgn]}
              scale={[x ? size * 0.55 : size * 0.3, y ? size * 0.55 : size * 0.3, z ? size * 0.55 : size * 0.3]}>
              <sphereGeometry args={[1, 24, 24]} />
              <meshStandardMaterial color={colors[k]} transparent opacity={e > 3 ? 0.35 : 0.22} depthWrite={false} />
            </mesh>,
          )
        }
      }
    }
  })
  return <group>{items}</group>
}

export default function AtomScene({ protons, neutrons, shells, configFull, mode, highlight, animate = true }: Props) {
  const maxR = 1.4 + shells.length * 0.95
  return (
    <Canvas camera={{ position: [0, 0, maxR * 2.3], fov: 45 }} dpr={[1, 2]} aria-label="3D atom model">
      <color attach="background" args={['#050b1a']} />
      <ambientLight intensity={0.6} />
      <pointLight position={[8, 8, 10]} intensity={60} />
      <directionalLight position={[-5, 3, 5]} intensity={1} />
      <Nucleus protons={protons} neutrons={neutrons} highlight={highlight} />
      {mode === 'orbital'
        ? <Orbitals configFull={configFull} />
        : shells.map((count, i) => (
          <ShellElectrons key={i} count={count} radius={1.4 + i * 0.95} tilt={(i * 0.6) % Math.PI} speed={animate ? 0.9 / (i + 1) : 0}
            mode={mode} dim={highlight !== null && highlight !== 'electron'} />
        ))}
      <OrbitControls enablePan={false} minDistance={2} maxDistance={maxR * 5} />
    </Canvas>
  )
}
