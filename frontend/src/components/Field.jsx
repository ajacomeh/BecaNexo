import { useState } from 'react'
import Icon from './Icon'

// Campo de contraseña con botón para mostrarla u ocultarla. El botón es de tipo «button» (no envía el formulario) y
// el campo conserva name y autocomplete, así que los gestores de contraseñas lo siguen reconociendo.
function PasswordInput({ id, disabled, ...props }) {
  const [visible, setVisible] = useState(false)
  const label = visible ? 'Ocultar contraseña' : 'Mostrar contraseña'
  return (
    <div className="password-input">
      <input id={id} disabled={disabled} {...props} type={visible ? 'text' : 'password'} />
      <button type="button" className="password-toggle" aria-controls={id} aria-pressed={visible} aria-label={label} title={label}
        disabled={disabled} onClick={() => setVisible(v => !v)}>
        <Icon name={visible ? 'hide' : 'show'} />
      </button>
    </div>
  )
}

export default function Field({ label, name, error, hint, ...props }) {
  const Input = props.type === 'password' ? PasswordInput : 'input'
  return (
    <div className="field">
      <label htmlFor={name}>{label}</label>
      <Input id={name} name={name} aria-invalid={Boolean(error)}
        aria-describedby={error ? `${name}-error` : hint ? `${name}-hint` : undefined} {...props} />
      {hint && !error && <p className="field-hint" id={`${name}-hint`}>{hint}</p>}
      {error && <p className="field-error" id={`${name}-error`}>{Array.isArray(error) ? error.join(' ') : error}</p>}
    </div>
  )
}
