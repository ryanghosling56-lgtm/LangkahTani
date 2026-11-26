// ============================================================
// LangkahTani - TypeScript Type Definitions
// ============================================================

// --- Button Component ---
export type ButtonVariant = 'primary' | 'secondary' | 'outline' | 'ghost' | 'danger'
export type ButtonSize = 'sm' | 'md' | 'lg'

export interface ButtonProps {
  variant?: ButtonVariant
  size?: ButtonSize
  disabled?: boolean
  loading?: boolean
  icon?: string
  iconPosition?: 'left' | 'right'
  fullWidth?: boolean
}

// --- Input Component ---
export type InputType = 'text' | 'email' | 'password' | 'number' | 'tel' | 'url' | 'search'

export interface InputProps {
  modelValue?: string | number
  type?: InputType
  label?: string
  placeholder?: string
  error?: string
  hint?: string
  disabled?: boolean
  required?: boolean
  icon?: string
}

// --- Card Component ---
export type CardPadding = 'none' | 'sm' | 'md' | 'lg'

export interface CardProps {
  padding?: CardPadding
  bordered?: boolean
  hoverable?: boolean
  clickable?: boolean
}

// --- Badge Component ---
export type BadgeVariant = 'default' | 'success' | 'warning' | 'danger' | 'info'
export type BadgeSize = 'sm' | 'md'

export interface BadgeProps {
  variant?: BadgeVariant
  size?: BadgeSize
  dot?: boolean
}

// --- IconButton Component ---
export interface IconButtonProps {
  icon: string
  variant?: ButtonVariant
  size?: ButtonSize
  disabled?: boolean
  tooltip?: string
}
