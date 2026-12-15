import React from 'react'
import django from 'django'

const translated = {
  noAnswerHint: django.gettext('This option is separate from the scale.'),
  selectOne: django.gettext('Please select one answer.')
}

export const LikertScale = ({
  choices,
  selectedChoiceId,
  onSelect,
  disabled = false,
  name,
  required = false,
  errorId,
  showHelpText = false
}) => {
  const scaleChoices = choices.filter((choice) => !choice.is_likert_no_answer)
  const noAnswerChoice = choices.find((choice) => choice.is_likert_no_answer)

  const renderOption = (choice, extraClass = '', number = null) => {
    const choiceKey = choice.key != null ? choice.key : choice.id
    const id = 'id_likert-' + choiceKey
    return (
      <label
        className={'poll-likert__option ' + extraClass}
        htmlFor={id}
        key={choiceKey}
      >
        <input
          className="poll-likert__input"
          type="radio"
          id={id}
          name={name}
          value={choice.id}
          checked={selectedChoiceId === choice.id}
          onChange={() => onSelect && onSelect(choice.id)}
          disabled={disabled}
          aria-label={choice.label}
          aria-required={required ? 'true' : undefined}
          aria-invalid={errorId ? 'true' : undefined}
          aria-describedby={errorId}
        />
        {number !== null && (
          <span className="poll-likert__number" aria-hidden="true">
            {number}
          </span>
        )}
        <span className="poll-likert__label">{choice.label}</span>
      </label>
    )
  }

  return (
    <div className="poll-likert">
      {showHelpText && (
        <div className="poll__help-text">{translated.selectOne}</div>
      )}

      <div className="poll-likert__scale">
        {scaleChoices.map((choice, scaleIndex) =>
          renderOption(choice, '', scaleIndex + 1)
        )}
      </div>

      {noAnswerChoice && (
        <div className="poll-likert__no-answer">
          <div className="poll-likert__divider" aria-hidden="true" />
          <div className="poll-likert__hint">{translated.noAnswerHint}</div>
          {renderOption(noAnswerChoice, 'poll-likert__option--no-answer')}
        </div>
      )}
    </div>
  )
}

export default LikertScale
