import { afterEach, expect, it, vi } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import AuthProvider from './auth/AuthProvider'
import { authApi, offersApi } from './api/client'
import App from './App'

afterEach(() => vi.restoreAllMocks())

// Menú de la navegación en móvil (el CSS decide cuándo se ve; aquí se prueban estado, foco y accesibilidad).
async function mount(rol, path = '/inicio') {
  vi.spyOn(authApi, 'me').mockResolvedValue({ id: 7, nombre: 'Persona de prueba', rol })
  vi.spyOn(offersApi, 'get').mockImplementation(async (ruta) => (ruta === 'notificaciones'
    ? { results: [], count: 0, no_leidas: 3 } : { results: [], count: 0 }))
  render(<MemoryRouter initialEntries={[path]}><AuthProvider><App /></AuthProvider></MemoryRouter>)
  await screen.findByRole('heading', { name: 'Hola, Persona de prueba' })
  // Se busca de nuevo en cada consulta: al cambiar de página se monta otro diseño.
  const panel = document.getElementById('menu-principal')
  return { panel, abierto: () => document.getElementById('menu-principal').classList.contains('is-open') }
}

it('cerrado por defecto, con aria-expanded, aria-controls y el contador de notificaciones en el botón', async () => {
  const { panel, abierto } = await mount('postulante')
  const boton = await screen.findByRole('button', { name: 'Menú, 3 notificaciones sin leer' })
  expect(boton).toHaveAttribute('aria-expanded', 'false')
  expect(boton).toHaveAttribute('aria-controls', 'menu-principal')
  expect(panel.tagName).toBe('ASIDE')
  expect(abierto()).toBe(false)
  expect(document.querySelector('.mobile-menu-backdrop')).toBeNull()
})

it('al abrir lleva el foco al primer enlace y bloquea el fondo; Escape lo cierra y devuelve el foco al botón', async () => {
  const { abierto } = await mount('postulante')
  const boton = await screen.findByRole('button', { name: /^Menú/ })
  await userEvent.click(boton)
  expect(boton).toHaveAttribute('aria-expanded', 'true')
  expect(abierto()).toBe(true)
  expect(document.body).toHaveClass('menu-movil-abierto')
  const nav = within(screen.getByRole('navigation', { name: 'Navegación principal' }))
  expect(nav.getByRole('link', { name: 'Inicio' })).toHaveFocus()

  await userEvent.keyboard('{Escape}')
  expect(boton).toHaveAttribute('aria-expanded', 'false')
  expect(abierto()).toBe(false)
  expect(boton).toHaveFocus()
  expect(document.body).not.toHaveClass('menu-movil-abierto')
})

it('se cierra al pulsar fuera del panel y al volver a pulsar «Menú»', async () => {
  const { abierto } = await mount('postulante')
  const boton = await screen.findByRole('button', { name: /^Menú/ })
  await userEvent.click(boton)
  await userEvent.click(document.querySelector('.mobile-menu-backdrop'))
  expect(abierto()).toBe(false)
  expect(boton).toHaveFocus()
  await userEvent.click(boton)
  expect(abierto()).toBe(true)
  await userEvent.click(boton)
  expect(abierto()).toBe(false)
})

it('se cierra al elegir una opción, también la de la página actual', async () => {
  const { abierto } = await mount('postulante')
  const boton = await screen.findByRole('button', { name: /^Menú/ })
  await userEvent.click(boton)
  const nav = within(screen.getByRole('navigation', { name: 'Navegación principal' }))
  await userEvent.click(nav.getByRole('link', { name: 'Inicio' }))
  expect(abierto()).toBe(false)
  await userEvent.click(boton)
  await userEvent.click(nav.getByRole('link', { name: 'Mis favoritas' }))
  expect(abierto()).toBe(false)
  const nuevoBoton = screen.getByRole('button', { name: /^Menú/ })
  expect(nuevoBoton).toHaveAttribute('aria-expanded', 'false')
  const navActual = within(screen.getByRole('navigation', { name: 'Navegación principal' }))
  expect(navActual.getByRole('link', { name: 'Mis favoritas' })).toHaveAttribute('aria-current', 'page')
})

it('administrador: mismo menú con sus opciones, la tarjeta del usuario y «Cerrar sesión» al final', async () => {
  const { panel } = await mount('administrador')
  const boton = await screen.findByRole('button', { name: 'Menú' })
  await userEvent.click(boton)
  const enPanel = within(panel)
  for (const opcion of ['Inicio', 'Explorar becas', 'Convocatorias', 'Entidades oferentes', 'Rastreo']) {
    expect(enPanel.getByRole('link', { name: opcion })).toBeInTheDocument()
  }
  expect(enPanel.getByText('Administrador')).toBeInTheDocument()
  const cerrar = enPanel.getByRole('button', { name: 'Cerrar sesión' })
  const elementos = [...panel.querySelectorAll('a, button')]
  expect(elementos.at(-1)).toBe(cerrar)
})
