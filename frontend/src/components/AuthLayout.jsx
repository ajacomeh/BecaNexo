import { Link } from 'react-router-dom'
import Icon from './Icon'

// Lo que ofrece BecaNexo, en tres líneas (todo existe en la aplicación). En pantallas pequeñas no se muestran.
const POINTS = [
  ['verified', 'Convocatorias revisadas contra las bases oficiales'],
  ['recommend', 'Recomendaciones según tu perfil'],
  ['notifications', 'Avisos de nuevas oportunidades'],
]

export default function AuthLayout({ children }) {
  return (
    <div className="auth-layout">
      <aside className="brand-panel" aria-label="BecaNexo">
        <Link className="brand" to="/" aria-label="BecaNexo, volver al inicio">BecaNexo</Link>
        <div className="brand-copy">
          <p className="brand-heading">Tu próximo paso <br />puede empezar <br />con una beca.</p>
          <p className="brand-description">Un espacio para conectar tu futuro<br className="hidden lg:block" /> con nuevas oportunidades.</p>
          <ul className="brand-points">
            {POINTS.map(([icon, text]) => <li key={icon}><Icon name={icon} /><span>{text}</span></li>)}
          </ul>
        </div>
      </aside>
      <main id="contenido" className="auth-main">
        <div className="auth-content">{children}</div>
        <footer className="auth-footer">BecaNexo · Proyecto de tesis</footer>
      </main>
    </div>
  )
}

// Enlaces secundarios bajo el formulario, separados de forma uniforme.
export function AuthLinks({ children }) {
  return <div className="auth-links">{children}</div>
}
