import { Html, OrbitControls } from '@react-three/drei'
import { Canvas } from '@react-three/fiber'
import { useMemo } from 'react'
import * as THREE from 'three'
import { atomColor, covalentRadius, vdwRadius } from '../../lib/chem'
import type { Atom3D, Bond3D } from '../../types'

export type MolStyle = 'ball_stick' | 'space_filling' | 'stick' | 'wireframe'

const UP = new THREE.Vector3(0, 1, 0)

function Cylinder({ from, to, radius, color, opacity = 1 }: {
  from: THREE.Vector3; to: THREE.Vector3; radius: number; color: string; opacity?: number
}) {
  const { pos, quat, len } = useMemo(() => {
    const dir = new THREE.Vector3().subVectors(to, from)
    const len = dir.length()
    const quat = new THREE.Quaternion().setFromUnitVectors(UP, dir.clone().normalize())
    return { pos: from.clone().add(to).multiplyScalar(0.5), quat, len }
  }, [from, to])
  return (
    <mesh position={pos} quaternion={quat}>
      <cylinderGeometry args={[radius, radius, len, 14]} />
      <meshStandardMaterial color={color} roughness={0.45} transparent={opacity < 1} opacity={opacity} />
    </mesh>
  )
}

function BondMesh({ a, b, bond, style }: { a: Atom3D; b: Atom3D; bond: Bond3D; style: MolStyle }) {
  const pa = new THREE.Vector3(a.x, a.y, a.z)
  const pb = new THREE.Vector3(b.x, b.y, b.z)
  const mid = pa.clone().add(pb).multiplyScalar(0.5)
  const order = style === 'ball_stick' ? Math.max(1, Math.min(3, bond.order)) : 1
  const r = style === 'stick' ? 0.15 : order > 1 ? 0.055 : 0.08
  // perpendicular offset for multiple bonds
  const dir = pb.clone().sub(pa).normalize()
  let perp = new THREE.Vector3().crossVectors(dir, new THREE.Vector3(0, 0, 1))
  if (perp.lengthSq() < 1e-3) perp = new THREE.Vector3().crossVectors(dir, new THREE.Vector3(0, 1, 0))
  perp.normalize().multiplyScalar(0.14)
  const offsets = order === 1 ? [0] : order === 2 ? [-0.5, 0.5] : [-1, 0, 1]
  if (style === 'wireframe') {
    const geo = new THREE.BufferGeometry().setFromPoints([pa, mid, mid, pb])
    geo.setAttribute('color', new THREE.Float32BufferAttribute([
      ...new THREE.Color(atomColor(a.element)).toArray(), ...new THREE.Color(atomColor(a.element)).toArray(),
      ...new THREE.Color(atomColor(b.element)).toArray(), ...new THREE.Color(atomColor(b.element)).toArray()], 3))
    return <primitive object={new THREE.LineSegments(geo, new THREE.LineBasicMaterial({ vertexColors: true }))} />
  }
  return (
    <group>
      {offsets.map((o) => {
        const off = perp.clone().multiplyScalar(o)
        const opacity = bond.ionic ? 0.35 : 1
        return (
          <group key={o}>
            <Cylinder from={pa.clone().add(off)} to={mid.clone().add(off)} radius={r} color={atomColor(a.element)} opacity={opacity} />
            <Cylinder from={mid.clone().add(off)} to={pb.clone().add(off)} radius={r} color={atomColor(b.element)} opacity={opacity} />
          </group>
        )
      })}
    </group>
  )
}

export interface SceneProps {
  atoms: Atom3D[]
  bonds: Bond3D[]
  style: MolStyle
  selected?: number | null
  onSelect?: (i: number | null) => void
  labels?: boolean
  autoRotate?: boolean
  background?: string
}

export function MoleculeObjects({ atoms, bonds, style, selected = null, onSelect, labels = false }: SceneProps) {
  const radius = (el: string) =>
    style === 'space_filling' ? vdwRadius(el) : style === 'stick' ? 0.15 : style === 'wireframe' ? 0.06 : 0.18 + covalentRadius(el) * 0.32
  return (
    <group>
      {style !== 'space_filling' && bonds.map((b, i) => <BondMesh key={i} a={atoms[b.a]} b={atoms[b.b]} bond={b} style={style} />)}
      {atoms.map((a, i) => (
        <mesh key={i} position={[a.x, a.y, a.z]}
          onClick={(e) => { e.stopPropagation(); onSelect?.(selected === i ? null : i) }}
          onPointerOver={(e) => { e.stopPropagation(); document.body.style.cursor = 'pointer' }}
          onPointerOut={() => { document.body.style.cursor = '' }}>
          <sphereGeometry args={[radius(a.element), 32, 32]} />
          <meshStandardMaterial color={atomColor(a.element)} roughness={0.35} metalness={0.05}
            emissive={selected === i ? '#22d3ee' : '#000000'} emissiveIntensity={selected === i ? 0.6 : 0} />
          {(labels || selected === i) && (
            <Html center distanceFactor={8} style={{ pointerEvents: 'none' }}>
              <span className="rounded bg-black/70 px-1 text-[11px] font-semibold text-white">
                {a.element}{a.charge ? (a.charge > 0 ? '⁺' : '⁻') : ''}{selected === i ? ` #${i + 1}` : ''}
              </span>
            </Html>
          )}
        </mesh>
      ))}
    </group>
  )
}

export default function MoleculeScene(props: SceneProps) {
  const extent = Math.max(2, ...props.atoms.map((a) => Math.hypot(a.x, a.y, a.z))) + 1.5
  return (
    <Canvas camera={{ position: [0, 0, extent * 2.4], fov: 40 }} dpr={[1, 2]} onPointerMissed={() => props.onSelect?.(null)} aria-label="3D molecule model">
      <color attach="background" args={[props.background ?? '#050b1a']} />
      <ambientLight intensity={0.55} />
      <directionalLight position={[5, 8, 6]} intensity={2.2} />
      <directionalLight position={[-6, -3, -4]} intensity={0.6} />
      <MoleculeObjects {...props} />
      <OrbitControls enablePan={false} autoRotate={props.autoRotate} autoRotateSpeed={1.2} minDistance={2} maxDistance={extent * 6} />
    </Canvas>
  )
}
