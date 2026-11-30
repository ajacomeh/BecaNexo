import { beforeEach, expect, it, vi } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import App from './App'
import AuthProvider from './auth/AuthProvider'
import { authApi, ApiError } from './api/client'

function mount(path) { render(<MemoryRouter initialEntries={[path]}><AuthProvider><App /></AuthProvider></MemoryRouter>) }
const input = (label) => screen.getByLabelText(label, { selector: 'input' })

beforeEach(() => { vi.spyOn(authApi, 'me').mockRejectedValue(new ApiError('Sin sesión', 403)) })

it('inicio de sesión: el botón alterna el tipo del campo, su etiqueta y aria-pressed, sin enviar el formulario', async () => {
  const login = vi.spyOn(authApi, 'login')
  mount('/login')
  await screen.findByRole('heading', { name: 'Inicia sesión' })
  const campo = input('Contraseña')
  const boton = screen.getByRole('button', { name: 'Mostrar contraseña' })
  expect(campo).toHaveAttribute('type', 'password')
  expect(boton).toHaveAttribute('type', 'button')
  expect(boton).toHaveAttribute('aria-pressed', 'false')
  expect(boton).toHaveAttribute('aria-controls', campo.id)
  // Los gestores de contraseñas siguen reconociendo el campo.
  expect(campo).toHaveAttribute('name', 'password')
  expect(campo).toHaveAttribute('autocomplete', 'current-password')

  await userEvent.click(boton)
  expect(campo).toHaveAttribute('type', 'text')
  expect(boton).toHaveAccessibleName('Ocultar contraseña')
  expect(boton).toHaveAttribute('aria-pressed', 'true')
  await userEvent.click(boton)
  expect(campo).toHaveAttribute('type', 'password')
  expect(boton).toHaveAccessibleName('Mostrar contraseña')

  expect(login).not.toHaveBeenCalled()
  expect(screen.queryByText('Ingresa tu correo electrónico.')).not.toBeInTheDocument()
})

it('el botón funciona con el teclado (Enter y Espacio) y tampoco envía el formulario', async () => {
  const login = vi.spyOn(authApi, 'login')
  mount('/login')
  await screen.findByRole('heading', { name: 'Inicia sesión' })
  await userEvent.type(input('Correo electrónico'), 'persona@example.com')
  await userEvent.type(input('Contraseña'), 'una-clave-de-prueba')
  const boton = screen.getByRole('button', { name: 'Mostrar contraseña' })
  boton.focus()
  await userEvent.keyboard('{Enter}')
  expect(input('Contraseña')).toHaveAttribute('type', 'text')
  await userEvent.keyboard(' ')
  expect(input('Contraseña')).toHaveAttribute('type', 'password')
  expect(input('Contraseña')).toHaveValue('una-clave-de-prueba')
  expect(login).not.toHaveBeenCalled()
})

it('registro: cada campo de contraseña tiene su propio botón, independiente del otro', async () => {
  mount('/registro')
  await screen.findByRole('heading', { name: 'Crea tu cuenta' })
  const botones = screen.getAllByRole('button', { name: 'Mostrar contraseña' })
  expect(botones).toHaveLength(2)
  expect(botones.map((b) => b.getAttribute('aria-controls'))).toEqual(['password', 'password_confirm'])
  await userEvent.click(botones[1])
  expect(input('Confirmar contraseña')).toHaveAttribute('type', 'text')
  expect(input('Contraseña')).toHaveAttribute('type', 'password')
  expect(input('Contraseña')).toHaveAttribute('autocomplete', 'new-password')
})

it('restablecimiento: los dos campos de contraseña nueva se pueden mostrar y ocultar', async () => {
  mount('/restablecer-contrasena#uid=MQ&token=token-de-prueba')
  await screen.findByRole('heading', { name: 'Crea una contraseña nueva' })
  const [nueva, confirmar] = screen.getAllByRole('button', { name: 'Mostrar contraseña' })
  await userEvent.click(nueva)
  expect(input('Contraseña nueva')).toHaveAttribute('type', 'text')
  expect(nueva).toHaveAttribute('aria-pressed', 'true')
  expect(confirmar).toHaveAttribute('aria-pressed', 'false')
  expect(input('Confirmar contraseña')).toHaveAttribute('type', 'password')
})

it('el panel muestra las tres líneas de BecaNexo y los enlaces secundarios van agrupados', async () => {
  mount('/login')
  await screen.findByRole('heading', { name: 'Inicia sesión' })
  const panel = within(screen.getByRole('complementary', { name: 'BecaNexo' }))
  for (const texto of ['Convocatorias revisadas contra las bases oficiales', 'Recomendaciones según tu perfil', 'Avisos de nuevas oportunidades']) {
    expect(panel.getByText(texto)).toBeInTheDocument()
  }
  const olvido = screen.getByRole('link', { name: '¿Olvidaste tu contraseña?' })
  const crear = screen.getByRole('link', { name: 'Crear una cuenta' })
  expect(olvido.parentElement).toBe(crear.parentElement)
  expect(olvido.parentElement).toHaveClass('auth-links')
})
