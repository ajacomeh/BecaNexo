import Icon from './Icon'
import { NavLink, useLocation } from 'react-router-dom'
import { useCallback, useEffect, useRef, useState } from 'react'
import { useAuth } from '../auth/context'
import { offersApi } from '../api/client'
import Button from './Button'
import Message from './Message'
import EditName from './EditName'

const ROLE_LABELS = { administrador: 'Administrador', postulante: 'Postulante' }
// Mismo punto de corte que el CSS: por encima se ve la barra lateral fija; por debajo, la barra superior con «Menú».
const ESCRITORIO = '(min-width: 951px)'

export default function ProfileLayout({ children }) {
  const { user, logout } = useAuth()
  const location = useLocation()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [editing, setEditing] = useState(false)
  const [saved, setSaved] = useState(false)
  const [unread, setUnread] = useState(0)
  // El menú recuerda la ruta en la que se abrió: al navegar a otra, queda cerrado sin efectos adicionales.
  const [menuPath, setMenuPath] = useState(null)
  const menuOpen = menuPath === location.pathname
  const toggleRef = useRef(null)
  const panelRef = useRef(null)
  const restoreFocus = useRef(false)
  useEffect(() => {
    if (user.rol !== 'postulante') return undefined
    let live = true
    let requestId = 0
    const refresh = () => {
      const id = ++requestId
      offersApi.get('notificaciones', { page_size: 1 })
        .then((data) => { if (live && id === requestId) setUnread(data.no_leidas || 0) })
        .catch(() => { if (live && id === requestId) setUnread(0) })
    }
    refresh()
    window.addEventListener('becanexo:notificaciones', refresh)
    return () => { live = false; window.removeEventListener('becanexo:notificaciones', refresh) }
  }, [user.rol])

  // Menú móvil: se cierra con Escape, al pulsar fuera, al elegir una opción y al pasar a escritorio.
  const closeMenu = useCallback((focusToggle = true) => {
    restoreFocus.current = focusToggle
    setMenuPath(null)
  }, [])
  useEffect(() => {
    if (!menuOpen) {
      if (restoreFocus.current) toggleRef.current?.focus()
      restoreFocus.current = false
      return undefined
    }
    panelRef.current?.querySelector('nav a')?.focus()
    document.body.classList.add('menu-movil-abierto')
    const onKey = (event) => { if (event.key === 'Escape') closeMenu() }
    const desktop = window.matchMedia?.(ESCRITORIO)
    const onDesktop = (event) => { if (event.matches) closeMenu(false) }
    document.addEventListener('keydown', onKey)
    desktop?.addEventListener?.('change', onDesktop)
    return () => {
      document.body.classList.remove('menu-movil-abierto')
      document.removeEventListener('keydown', onKey)
      desktop?.removeEventListener?.('change', onDesktop)
    }
  }, [menuOpen, closeMenu])

  async function leave() {
    if (busy) return
    setBusy(true)
    try { await logout() } catch (failure) { setError(failure.message) }
    finally { setBusy(false) }
  }
  const menuLabel = unread ? `Menú, ${unread} notificaciones sin leer` : 'Menú'
  return <div className="profile-layout">
    {/* Solo en móvil y tableta (CSS): barra superior de una fila con el botón que abre el menú. Es un div y no un
        header para que la página conserve un único landmark «banner» (la cabecera de .profile-body). */}
    <div className="mobile-topbar">
      <span className="brand">BecaNexo</span>
      <button type="button" ref={toggleRef} className="mobile-menu-toggle" aria-expanded={menuOpen} aria-controls="menu-principal"
        aria-label={menuLabel} onClick={() => (menuOpen ? closeMenu() : setMenuPath(location.pathname))}>
        <Icon name={menuOpen ? 'cancel' : 'menu'} /><span>Menú</span>
        {unread > 0 && <span className="notification-nav-count" aria-hidden="true">{unread}</span>}
      </button>
    </div>
    {menuOpen && <div className="mobile-menu-backdrop" aria-hidden="true" onClick={() => closeMenu()} />}
    <aside id="menu-principal" ref={panelRef} className={`profile-sidebar${menuOpen ? ' is-open' : ''}`}>
      <span className="brand">BecaNexo</span><p className="sidebar-tag">TU PRÓXIMA OPORTUNIDAD</p>
      <nav aria-label="Navegación principal" onClick={(event) => { if (menuOpen && event.target.closest('a')) closeMenu(false) }}>
        <NavLink to="/inicio"><Icon name="home" /><span>Inicio</span></NavLink>
        {user.rol === 'postulante' && <><NavLink to="/perfil"><Icon name="profile" /><span>Mi perfil académico</span></NavLink><NavLink to="/preferencias"><Icon name="preferences" /><span>Idiomas y preferencias</span></NavLink></>}
        <NavLink to="/becas"><Icon name="explore" /><span>Explorar becas</span></NavLink>
        {user.rol === 'postulante' && <NavLink to="/favoritos"><Icon name="favorite" /><span>Mis favoritas</span></NavLink>}
        {user.rol === 'postulante' && <NavLink to="/notificaciones" aria-label={unread ? `Notificaciones, ${unread} sin leer` : undefined}><Icon name="notifications" /><span>Notificaciones</span>{unread > 0 && <span className="notification-nav-count" aria-hidden="true">{unread}</span>}</NavLink>}
        {user.rol === 'administrador' && <><NavLink to="/gestion/convocatorias"><Icon name="offers" /><span>Convocatorias</span></NavLink><NavLink to="/gestion/instituciones"><Icon name="institutions" /><span>Entidades oferentes</span></NavLink><NavLink to="/gestion/rastreo"><Icon name="crawling" /><span>Rastreo</span></NavLink></>}
      </nav>
      {/* Bloque de usuario: nombre (con edición para el administrador) y el rol como etiqueta; sin avatar. */}
      <div className="sidebar-account"><div className="sidebar-user"><div className="sidebar-name"><span>{user.nombre}</span>{user.rol === 'administrador' && <button type="button" className="edit-name-link" aria-label="Editar nombre" title="Editar nombre" disabled={busy} onClick={() => { setSaved(false); setEditing(true) }}><Icon name="edit" /></button>}</div>
        <span className="sidebar-role">{ROLE_LABELS[user.rol] || user.rol}</span></div>
        {saved && <span role="status">Nombre actualizado.</span>}
        <Button icon="logout" className="button-outline" busy={busy} onClick={leave}>{busy ? 'Cerrando sesión…' : 'Cerrar sesión'}</Button>
        <Message>{error}</Message>
      </div>
    </aside>
    {editing && <EditName onClose={() => setEditing(false)} onSaved={() => { setEditing(false); setSaved(true) }} />}
    <div className="profile-body"><header className="profile-topbar">{user.rol === 'administrador' ? 'Espacio de administración' : 'Tu espacio de oportunidades'} <span>BecaNexo</span></header>
      <main id="contenido" className="profile-main">{children}</main>
      <footer className="home-footer">BecaNexo · Proyecto de tesis</footer>
    </div>
  </div>
}
