import { describe, expect, it, vi, beforeEach } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { LoginPage } from '@/pages/LoginPage'
import { RegisterPage } from '@/pages/RegisterPage'

const mockLogin = vi.fn()
const mockRegister = vi.fn()
const mockNavigate = vi.fn()

vi.mock('@/context/AuthContext', () => ({
  useAuth: () => ({
    user: null,
    loading: false,
    login: mockLogin,
    register: mockRegister,
    logout: vi.fn(),
    refreshUser: vi.fn(),
    setUser: vi.fn(),
  }),
}))

vi.mock('react-router-dom', async () => {
  const actual = await vi.importActual<typeof import('react-router-dom')>('react-router-dom')
  return {
    ...actual,
    useNavigate: () => mockNavigate,
  }
})

describe('Authentication Forms', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('renders login page with official logo, show/hide password, remember-me, and validation', async () => {
    const user = userEvent.setup()
    render(
      <MemoryRouter>
        <LoginPage />
      </MemoryRouter>
    )

    const logo = screen.getByAltText('NAGOMI official cherry blossom logo')
    expect(logo).toHaveAttribute('src', '/assets/nagomi-logo.png')

    const passwordInput = screen.getByLabelText('Password')
    expect(passwordInput).toHaveAttribute('type', 'password')

    await user.click(screen.getByRole('button', { name: 'Show password' }))
    expect(passwordInput).toHaveAttribute('type', 'text')

    await user.click(screen.getByRole('button', { name: 'Sign in to NAGOMI' }))
    expect(screen.getByRole('alert')).toHaveTextContent('valid email address')

    await user.type(screen.getByLabelText('Email address'), 'user@example.com')
    await user.type(passwordInput, 'StrongPass!123')
    await user.click(screen.getByLabelText('Remember me for 14 days'))
    mockLogin.mockResolvedValueOnce({ id: 'u1', email: 'user@example.com' })

    await user.click(screen.getByRole('button', { name: 'Sign in to NAGOMI' }))
    expect(mockLogin).toHaveBeenCalledWith('user@example.com', 'StrongPass!123', true)
  })

  it('validates registration password strength, confirmation, and terms acceptance', async () => {
    const user = userEvent.setup()
    render(
      <MemoryRouter>
        <RegisterPage />
      </MemoryRouter>
    )

    const logo = screen.getByAltText('NAGOMI official cherry blossom logo')
    expect(logo).toHaveAttribute('src', '/assets/nagomi-logo.png')

    await user.type(screen.getByLabelText('Full name'), 'Hana Mori')
    await user.type(screen.getByLabelText('Email address'), 'hana@example.com')
    await user.type(screen.getByLabelText('Password'), 'weak')
    expect(screen.getByText('Weak')).toBeInTheDocument()

    await user.clear(screen.getByLabelText('Password'))
    await user.type(screen.getByLabelText('Password'), 'StrongPass!123')
    expect(screen.getByText('Strong')).toBeInTheDocument()

    await user.type(screen.getByLabelText('Confirm password'), 'Mismatch!123')
    await user.click(screen.getByRole('button', { name: 'Create account' }))
    expect(screen.getByRole('alert')).toHaveTextContent('Passwords do not match')

    await user.clear(screen.getByLabelText('Confirm password'))
    await user.type(screen.getByLabelText('Confirm password'), 'StrongPass!123')
    await user.click(screen.getByRole('button', { name: 'Create account' }))
    expect(screen.getByRole('alert')).toHaveTextContent('accept the terms')

    await user.click(screen.getByRole('checkbox'))
    mockRegister.mockResolvedValueOnce({ id: 'u2', email: 'hana@example.com' })
    await user.click(screen.getByRole('button', { name: 'Create account' }))
    expect(mockRegister).toHaveBeenCalledTimes(1)
  })
})
