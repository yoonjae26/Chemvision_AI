import { getStructure } from '../../services/data'
import { useApi } from '../../components/ui'
import MoleculeScene from './MoleculeScene'

export default function HeroMolecule() {
  const { data } = useApi(() => getStructure('c6h12o6'))
  if (!data) return null
  return (
    <div className="h-full overflow-hidden rounded-xl">
      <MoleculeScene atoms={data.atoms} bonds={data.bonds} style="ball_stick" autoRotate background="#0a1428" />
    </div>
  )
}
