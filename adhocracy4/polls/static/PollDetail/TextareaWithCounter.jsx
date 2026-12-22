import React, { useEffect, useRef } from 'react'
import django from 'django'
import { CharCounter } from './CharCounter'
import FormFieldError from '../../../static/FormFieldError'

const translated = {
  specify: django.gettext('Please specify:')
}

export const TextareaWithCounter = ({
  value,
  onChange,
  disabled,
  error,
  id,
  questionType = 'other',
  required = false,
  errorField,
  errorId,
  showError = true
}) => {
  // textarea rows and character length based on question type
  const rowSize = questionType === 'open' ? 6 : 3
  const textareaModifier = {
    open: ' a4-textarea-with-counter__textarea--open',
    other: ' a4-textarea-with-counter__textarea--other'
  }[questionType] || ''
  const maxLength = questionType === 'open' ? 4000 : 250
  const textareaRef = useRef(null)

  const handleDynamicHeight = (textarea) => {
    if (!textarea) return
    textarea.style.height = 'auto'
    textarea.style.height = textarea.scrollHeight + 'px'
  }

  useEffect(() => {
    handleDynamicHeight(textareaRef.current)
  }, [value])

  const handleInputChange = (e) => {
    onChange(e)
    handleDynamicHeight(e.target)
  }

  const field = errorField || id
  const hasError = Boolean(error && error[field] && error[field].length > 0)
  const fieldErrorId = errorId || ('id_error-' + field)
  const ariaInvalid = hasError ? 'true' : 'false'
  const describedByIds = [
    hasError ? fieldErrorId : null,
    'id_char-count-' + id
  ].filter(Boolean).join(' ')

  return (
    <div id={'textarea-with-counter-' + id} className="a4-textarea-with-counter" role="region" data-testid="textarea-with-counter">
      <label className="a4-sr-only" htmlFor={'id_choice-' + id + '-' + questionType}>
        {translated.specify}
      </label>
      <textarea
        ref={textareaRef}
        className={'a4-textarea-with-counter__textarea' + textareaModifier}
        name="question"
        id={'id_choice-' + id + '-' + questionType}
        value={value}
        maxLength={maxLength}
        onChange={handleInputChange}
        disabled={disabled}
        aria-invalid={ariaInvalid}
        aria-required={required ? 'true' : undefined}
        aria-describedby={describedByIds}
        rows={rowSize}
      />
      <CharCounter value={value} max={maxLength} id={'id_char-count-' + id} />
      {showError && error && (
        <FormFieldError id={fieldErrorId} error={error} field={field} role="alert" />
      )}
    </div>
  )
}
