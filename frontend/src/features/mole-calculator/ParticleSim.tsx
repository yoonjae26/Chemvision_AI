import { OrbitControls } from '@react-three/drei'
import { Canvas, useFrame } from '@react-three/fiber'
import { useLayoutEffect, useMemo, useRef } from 'react'
import * as THREE from 'three'

const BOX = 4
const MAX = 600

function Particles({ count, color }: { count: number; color: string }) {
  const ref = useRef<THREE.InstancedMesh>(null)
  const state = useMemo(() => Array.from({ length: MAX }, (_, i) => {
    const r = (k: number) => ((Math.sin(i * 12.9898 + k * 78.233) * 43758.5453) % 1 + 1) % 1 // deterministic
    return {
      p: new THREE.Vector3((r(1) - 0.5) * BOX, (r(2) - 0.5) * BOX, (r(3) - 0.5) * BOX),
      v: new THREE.Vector3(r(4) - 0.5, r(5) - 0.5, r(6) - 0.5).multiplyScalar(0.8),
    }
  }), [])
  const m = useMemo(() => new THREE.Matrix4(), [])
  useLayoutEffect(() => { if (ref.current) ref.current.count = count }, [count])
  useFrame((_, dt) => {
    const mesh = ref.current
    if (!mesh) return
    const h = BOX / 2
    for (let i = 0; i < count; i++) {
      const s = state[i]
      s.p.addScaledVector(s.v, Math.min(dt, 0.05))
      for (const ax of ['x', 'y', 'z'] as const) {
        if (s.p[ax] > h || s.p[ax] < -h) { s.v[ax] *= -1; s.p[ax] = Math.max(-h, Math.min(h, s.p[ax])) }
      }
      m.makeTranslation(s.p.x, s.p.y, s.p.z)
      mesh.setMatrixAt(i, m)
    }
    mesh.instanceMatrix.needsUpdate = true
  })
  return (
    <instancedMesh ref={ref} args={[undefined, undefined, MAX]}>
      <sphereGeometry args={[0.07, 10, 10]} />
      <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.35} />
    </instancedMesh>
  )
}

export default function ParticleSim({ count, color = '#22d3ee' }: { count: number; color?: string }) {
  return (
    <Canvas camera={{ position: [0, 0, 8.5], fov: 45 }} dpr={[1, 2]} aria-label={`${count} dots`}>
      <color attach="background" args={['#050b1a']} />
      <ambientLight intensity={0.8} />
      <pointLight position={[6, 6, 8]} intensity={40} />
      <mesh><boxGeometry args={[BOX + 0.2, BOX + 0.2, BOX + 0.2]} /><meshBasicMaterial color="#26406e" wireframe /></mesh>
      <Particles count={Math.min(count, MAX)} color={color} />
      <OrbitControls enablePan={false} enableZoom={false} autoRotate autoRotateSpeed={0.4} />
    </Canvas>
  )
}
