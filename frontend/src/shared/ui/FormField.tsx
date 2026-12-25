import {
  forwardRef,
  useId,
  useState,
  type InputHTMLAttributes,
} from 'react';
import { Eye, EyeOff } from 'lucide-react';

export interface FormFieldProps
  extends Omit<InputHTMLAttributes<HTMLInputElement>, 'id'> {
  id?: string;
  label: string;
  helperText?: string;
  error?: string | null;
  reserveErrorSpace?: boolean;
  enablePasswordToggle?: boolean;
}

export const FormField = forwardRef<HTMLInputElement, FormFieldProps>(
  function FormField(
    {
      id,
      label,
      helperText,
      error,
      reserveErrorSpace = false,
      enablePasswordToggle = false,
      type = 'text',
      className = '',
      disabled = false,
      ...rest
    },
    ref,
  ) {
    const generatedId = useId();
    const inputId = id ?? generatedId;
    const helperId = `${inputId}-helper`;
    const errorId = `${inputId}-error`;
    const [showPassword, setShowPassword] = useState(false);

    const isPasswordToggleEnabled =
      type === 'password' && enablePasswordToggle;
    const resolvedType =
      isPasswordToggleEnabled && showPassword ? 'text' : type;

    const describedByIds: string[] = [];
    if (helperText) describedByIds.push(helperId);
    if (error) describedByIds.push(errorId);

    return (
      <div className="w-full space-y-1.5">
        <label
          htmlFor={inputId}
          className="block text-sm font-medium text-primary"
        >
          {label}
        </label>
        <div className="relative flex items-center">
          <input
            {...rest}
            ref={ref}
            id={inputId}
            type={resolvedType}
            disabled={disabled}
            aria-invalid={Boolean(error) || undefined}
            aria-describedby={
              describedByIds.length > 0 ? describedByIds.join(' ') : undefined
            }
            className={[
              'min-h-11 w-full rounded-xl border bg-surface px-3 py-2.5 text-base text-primary placeholder:text-secondary transition-colors motion-reduce:transition-none',
              isPasswordToggleEnabled ? 'pr-12' : '',
              error
                ? 'border-danger-text'
                : 'border-input',
              disabled ? 'cursor-not-allowed opacity-65' : '',
              className,
            ]
              .filter(Boolean)
              .join(' ')}
          />
          {isPasswordToggleEnabled ? (
            <button
              type="button"
              onClick={() => setShowPassword((prev) => !prev)}
              aria-label={showPassword ? 'Ocultar senha' : 'Mostrar senha'}
              aria-pressed={showPassword}
              disabled={disabled}
              className="absolute right-0 top-0 min-h-11 min-w-11 inline-flex items-center justify-center rounded-xl text-secondary hover:text-primary"
            >
              {showPassword ? (
                <EyeOff className="h-5 w-5" aria-hidden="true" />
              ) : (
                <Eye className="h-5 w-5" aria-hidden="true" />
              )}
            </button>
          ) : null}
        </div>
        {helperText ? (
          <p id={helperId} className="text-sm text-secondary leading-snug">
            {helperText}
          </p>
        ) : null}
        {error ? (
          <p
            id={errorId}
            role="alert"
            className="min-h-[20px] text-sm font-medium text-danger-text leading-snug"
          >
            {error}
          </p>
        ) : reserveErrorSpace ? (
          <div className="min-h-[20px]" aria-hidden="true" />
        ) : null}
      </div>
    );
  },
);
