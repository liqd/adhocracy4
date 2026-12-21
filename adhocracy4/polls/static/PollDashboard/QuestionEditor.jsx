import React, { useState } from 'react'
import django from 'django'

import FormFieldError from '../../../static/FormFieldError'
import QuestionImageUploadButton from './QuestionImageUploadButton'
import { getQuestionType, QUESTION_TYPES } from './utils'

const TRANSLATED = {
  question: django.gettext('Question'),
  questionOfTotal: django.gettext('%(number)s of %(total)s'),
  moveUp: django.gettext('Move question up'),
  moveDown: django.gettext('Move question down'),
  questionLabel: django.gettext('Question'),
  required: django.gettext('This field is required'),
  answerType: django.gettext('Answer type'),
  openText: django.gettext('Open Text'),
  singleChoice: django.gettext('Single choice'),
  multipleChoice: django.gettext('Multiple choice'),
  likert: django.gettext('Likert scale'),
  confidential: django.gettext('Do not display answers publicly'),
  answer: django.pgettext('noun', 'Answer'),
  other: django.gettext('Other'),
  remove: django.gettext('remove'),
  addAnswer: django.gettext('Answer option'),
  addOpenAnswer: django.gettext('Open answer'),
  addExplanation: django.gettext('Explanation'),
  explanation: django.gettext('Explanation'),
  likertScalePoint: django.gettext('Item %(number)s'),
  likertScalePointStrongestOpposition: django.gettext(
    'Item %(number)s · strongest opposition'
  ),
  likertScalePointNeutral: django.gettext('Item %(number)s · Neutral'),
  likertScalePointHighestSupport: django.gettext(
    'Item %(number)s · highest level of support'
  ),
  noAnswer: django.gettext('No answer'),
  removeNoAnswerWarning: django.gettext(
    'Removing this answer option will delete existing answers.'
  ),
  removeAnswerOption: django.gettext('Remove answer option'),
  clearText: django.gettext('Clear text'),
  typeWarning: django.gettext(
    'Changing the answer type may delete existing answers to this question.'
  ),
  changeType: django.gettext('Change answer type'),
  cancel: django.gettext('Cancel')
}

export const QuestionEditor = (props) => {
  const {
    question,
    index,
    total,
    errors,
    questionImagesEnabled,
    likertEnabled,
    pendingTypeChange,
    onMove
  } = props

  const [hasHelptext, setHasHelptext] = useState(Boolean(question.help_text))
  const questionType = getQuestionType(question)
  const isLikert = questionType === QUESTION_TYPES.LIKERT
  const showLikert = Boolean(likertEnabled) || isLikert
  const hasOtherOption = question.choices.some((choice) => choice.is_other_choice)
  const hasNoAnswerOption = question.choices.some(
    (choice) => choice.is_likert_no_answer
  )
  const regularChoices = question.choices.filter((choice) => !choice.is_other_choice)
  const scaleChoices = question.choices.filter(
    (choice) => !choice.is_likert_no_answer
  )
  const visibleChoices = question.choices

  // Turning the explanation off also clears it, otherwise the hidden text
  // would still be saved and would reappear when the editor is reopened.
  const toggleHelptext = () => {
    const next = !hasHelptext
    setHasHelptext(next)
    if (!next) {
      props.onHelpTextChange('')
    }
  }

  const handleTypeClick = (type) => {
    if (props.onTypeChange) {
      props.onTypeChange(type)
      return
    }
    // Backwards compatible fallback for consumers that still pass the old
    // separate handlers.
    if (type === QUESTION_TYPES.LIKERT) {
      props.onLikertChange && props.onLikertChange(true)
      return
    }
    props.onOpenChange && props.onOpenChange(type === QUESTION_TYPES.OPEN)
    if (type !== QUESTION_TYPES.OPEN) {
      props.onMultipleChoiceChange &&
        props.onMultipleChoiceChange(type === QUESTION_TYPES.MULTIPLE)
    }
  }

  const answerTypeButton = (type, label, active) => (
    <button
      type="button"
      className={
        'btn poll-management__answer-type-btn' +
        (active ? ' poll-management__answer-type-btn--active' : '')
      }
      onClick={() => handleTypeClick(type)}
      aria-pressed={active}
    >
      {label}
    </button>
  )

  const renderOtherChoice = (choice) => (
    <div key={choice.key} className="poll-management__choice form-group">
      <div>
        {TRANSLATED.other}
        <span
          role="presentation"
          title={TRANSLATED.required}
          className="poll-management__required"
        >
          *
        </span>
        {choice.id && (
          <span className="editpoll__help-text"> Id: A{choice.id}</span>
        )}
      </div>
      <div className="input-group">
        <input
          type="text"
          className="input-group__input"
          value={TRANSLATED.other}
          disabled
          aria-label={TRANSLATED.other}
        />
        <span className="input-group__after">
          <button
            type="button"
            className="btn poll-management__choice-delete"
            onClick={props.onOtherChoiceToggle}
            title={TRANSLATED.remove}
          >
            <i className="fa fa-times" aria-label={TRANSLATED.remove} />
          </button>
        </span>
      </div>
    </div>
  )

  const renderAnswerOption = (choice) => {
    const actualIndex = question.choices.indexOf(choice)
    const choiceErrors = errors.choices?.[actualIndex] || {}
    if (choice.is_other_choice) {
      return renderOtherChoice(choice)
    }
    return (
      <div key={choice.key} className="poll-management__choice form-group">
        <label htmlFor={'id_choices-' + choice.key + '-name'}>
          {TRANSLATED.answer +
            ' #' +
            (regularChoices.findIndex((regular) => regular.key === choice.key) + 1)}
          <span
            role="presentation"
            title={TRANSLATED.required}
            className="poll-management__required"
          >
            *
          </span>
          {choice.id && (
            <span className="editpoll__help-text"> Id: A{choice.id}</span>
          )}
        </label>
        <div className="input-group">
          <input
            id={'id_choices-' + choice.key + '-name'}
            name={'choices-' + choice.key + '-name'}
            type="text"
            className="input-group__input"
            value={choice.label}
            onChange={(e) => props.onChoiceLabelChange(actualIndex, e.target.value)}
            aria-invalid={choiceErrors.label ? 'true' : 'false'}
          />
          <span className="input-group__after">
            <button
              type="button"
              className="btn poll-management__choice-delete"
              onClick={() => props.onChoiceDelete(actualIndex)}
              disabled={question.choices.length < 3}
              title={TRANSLATED.remove}
            >
              <i className="fa fa-times" aria-label={TRANSLATED.remove} />
            </button>
          </span>
        </div>
        <FormFieldError
          id={'id_error-choice-' + choice.key}
          error={choiceErrors}
          field="label"
        />
      </div>
    )
  }

  const getLikertScalePointLabel = (number) => {
    let label = TRANSLATED.likertScalePoint
    if (number === 1) {
      label = TRANSLATED.likertScalePointStrongestOpposition
    } else if (number === 3) {
      label = TRANSLATED.likertScalePointNeutral
    } else if (number === 5) {
      label = TRANSLATED.likertScalePointHighestSupport
    }
    return django.interpolate(label, { number }, true)
  }

  const renderExplanationToggle = () => (
    <button
      type="button"
      className={
        'btn poll-management__btn' +
        (hasHelptext ? ' poll-management__btn--active' : '')
      }
      onClick={toggleHelptext}
      aria-pressed={hasHelptext}
    >
      <i
        className={'fa ' + (hasHelptext ? 'fa-check' : 'fa-plus')}
        aria-hidden="true"
      />
      {' '}
      {TRANSLATED.addExplanation}
    </button>
  )

  const renderConfidentialCheckbox = () => (
    <div className="form-check poll-management__confidential">
      <label
        className="form-check__label"
        htmlFor={'id_questions-' + question.key + '-is_confidential'}
      >
        <input
          type="checkbox"
          id={'id_questions-' + question.key + '-is_confidential'}
          name={'questions-' + question.key + '-is_confidential'}
          checked={question.is_confidential || false}
          onChange={(e) => props.onConfidentialChange(e.target.checked)}
        />
        &nbsp;
        {TRANSLATED.confidential}
      </label>
    </div>
  )

  const renderLikertEditor = () => (
    <div className="poll-management__answers poll-management__likert">
      <h4 className="poll-management__answers-title">{TRANSLATED.answer}</h4>
      {scaleChoices.map((choice, scaleIndex) => {
        const actualIndex = question.choices.indexOf(choice)
        const choiceErrors = errors.choices?.[actualIndex] || {}
        return (
          <div key={choice.key} className="poll-management__choice form-group">
            <label htmlFor={'id_choices-' + choice.key + '-name'}>
              {getLikertScalePointLabel(scaleIndex + 1)}
              <span
                role="presentation"
                title={TRANSLATED.required}
                className="poll-management__required"
              >
                *
              </span>
              {choice.id && (
                <span className="editpoll__help-text"> Id: A{choice.id}</span>
              )}
            </label>
            <div className="input-group">
              <span
                className="input-group__before poll-management__likert-number"
                aria-hidden="true"
              >
                {scaleIndex + 1}
              </span>
              <input
                id={'id_choices-' + choice.key + '-name'}
                name={'choices-' + choice.key + '-name'}
                type="text"
                className="input-group__input"
                value={choice.label}
                onChange={(e) => props.onChoiceLabelChange(actualIndex, e.target.value)}
                aria-invalid={choiceErrors.label ? 'true' : 'false'}
                required
              />
              <button
                type="button"
                className="poll-management__likert-clear"
                onClick={() => props.onChoiceLabelChange(actualIndex, '')}
                disabled={!choice.label}
                title={TRANSLATED.clearText}
                aria-label={TRANSLATED.clearText}
              >
                <i className="fa fa-times" aria-hidden="true" />
              </button>
            </div>
            <FormFieldError
              id={'id_error-choice-' + choice.key}
              error={choiceErrors}
              field="label"
            />
          </div>
        )
      })}

      <div className="poll-management__buttons">
        <button
          type="button"
          className={
            'btn poll-management__btn' +
            (hasNoAnswerOption ? ' poll-management__btn--active' : '')
          }
          onClick={props.onNoAnswerToggle}
          aria-pressed={hasNoAnswerOption}
        >
          <i
            className={
              'fa ' + (hasNoAnswerOption ? 'fa-check' : 'fa-plus')
            }
            aria-hidden="true"
          />
          {' '}
          {TRANSLATED.noAnswer}
        </button>
        {renderExplanationToggle()}
      </div>

      {props.pendingNoAnswerRemoval && (
        <div className="poll-management__type-warning" role="alert">
          <p>{TRANSLATED.removeNoAnswerWarning}</p>
          <div className="poll-management__buttons">
            <button
              type="button"
              className="btn btn--primary"
              onClick={props.onConfirmNoAnswerRemoval}
            >
              {TRANSLATED.removeAnswerOption}
            </button>
            <button
              type="button"
              className="btn poll-management__btn"
              onClick={props.onCancelNoAnswerRemoval}
            >
              {TRANSLATED.cancel}
            </button>
          </div>
        </div>
      )}

      {renderConfidentialCheckbox()}
    </div>
  )

  return (
    <section className="poll-management__editor">
      <header className="poll-management__editor-header">
        <h3 className="poll-management__editor-title">
          {django.interpolate(TRANSLATED.questionOfTotal, { number: index + 1, total }, true)}
        </h3>
        <div className="btn-group poll-management__editor-nav" role="group">
          <button
            type="button"
            className="btn poll-management__nav-button"
            onClick={() => onMove(-1)}
            disabled={index === 0}
            title={TRANSLATED.moveUp}
            aria-label={TRANSLATED.moveUp}
          >
            <i className="fa fa-chevron-up" aria-hidden="true" />
          </button>
          <button
            type="button"
            className="btn poll-management__nav-button"
            onClick={() => onMove(1)}
            disabled={index === total - 1}
            title={TRANSLATED.moveDown}
            aria-label={TRANSLATED.moveDown}
          >
            <i className="fa fa-chevron-down" aria-hidden="true" />
          </button>
        </div>
      </header>

      <div className="form-group">
        <label htmlFor={'id_questions-' + question.key + '-name'}>
          {TRANSLATED.questionLabel}
          <span
            role="presentation"
            title={TRANSLATED.required}
            className="poll-management__required"
          >
            *
          </span>
          {question.id && (
            <span className="editpoll__help-text"> Id: Q{question.id}</span>
          )}
          <input
            type="text"
            id={'id_questions-' + question.key + '-name'}
            name={'questions-' + question.key + '-name'}
            value={question.label}
            onChange={(e) => props.onLabelChange(e.target.value)}
            aria-invalid={errors.label ? 'true' : 'false'}
            aria-describedby={errors.label ? 'id_error-' + question.key : undefined}
            required
          />
        </label>
        <FormFieldError id={'id_error-' + question.key} error={errors} field="label" />
      </div>

      {questionImagesEnabled && (
        <QuestionImageUploadButton
          id={question.key}
          question={question}
          onImageChange={(base64) => props.onImageChange(question.key, base64)}
          errors={errors}
          helpText={question.image_help_text}
          altText={question.image_alt_text}
          onAltTextChange={props.onAltTextChange}
        />
      )}

      {!isLikert && renderConfidentialCheckbox()}

      <fieldset className="poll-management__answer-type form-fieldset">
        <legend>{TRANSLATED.answerType}</legend>
        <div className="poll-management__answer-type-group" role="group">
          {answerTypeButton(
            QUESTION_TYPES.OPEN,
            TRANSLATED.openText,
            questionType === QUESTION_TYPES.OPEN
          )}
          {answerTypeButton(
            QUESTION_TYPES.MULTIPLE,
            TRANSLATED.multipleChoice,
            questionType === QUESTION_TYPES.MULTIPLE
          )}
          {answerTypeButton(
            QUESTION_TYPES.SINGLE,
            TRANSLATED.singleChoice,
            questionType === QUESTION_TYPES.SINGLE
          )}
          {showLikert &&
            answerTypeButton(
              QUESTION_TYPES.LIKERT,
              TRANSLATED.likert,
              questionType === QUESTION_TYPES.LIKERT
            )}
        </div>
        <FormFieldError
          id={'id_error-likert-' + question.key}
          error={errors}
          field="is_likert"
        />
      </fieldset>

      {pendingTypeChange && (
        <div className="poll-management__type-warning" role="alert">
          <p>{TRANSLATED.typeWarning}</p>
          <div className="poll-management__buttons">
            <button
              type="button"
              className="btn btn--primary"
              onClick={props.onConfirmTypeChange}
            >
              {TRANSLATED.changeType}
            </button>
            <button
              type="button"
              className="btn poll-management__btn"
              onClick={props.onCancelTypeChange}
            >
              {TRANSLATED.cancel}
            </button>
          </div>
        </div>
      )}

      {!question.is_open && !isLikert && (
        <div className="poll-management__answers">
          <h4 className="poll-management__answers-title">{TRANSLATED.answer}</h4>
          {visibleChoices.map((choice) => renderAnswerOption(choice))}

          <div className="poll-management__buttons">
            <button
              type="button"
              className="btn poll-management__btn"
              onClick={props.onChoiceAppend}
            >
              <i className="fa fa-plus" aria-hidden="true" />
              {' '}
              {TRANSLATED.addAnswer}
            </button>
            <button
              type="button"
              className={
                'btn poll-management__btn' +
                (hasOtherOption ? ' poll-management__btn--active' : '')
              }
              onClick={props.onOtherChoiceToggle}
              aria-pressed={hasOtherOption}
            >
              <i
                className={'fa ' + (hasOtherOption ? 'fa-check' : 'fa-plus')}
                aria-hidden="true"
              />
              {' '}
              {TRANSLATED.addOpenAnswer}
            </button>
          </div>
        </div>
      )}

      {isLikert && renderLikertEditor()}

      {!isLikert && (
        <div className="poll-management__buttons">
          {renderExplanationToggle()}
        </div>
      )}

      {hasHelptext && (
        <div className="form-group poll-management__explanation">
          <label htmlFor={'id_helptext-' + question.key + '-name'}>
            {TRANSLATED.explanation}
            <span
              role="presentation"
              title={TRANSLATED.required}
              className="poll-management__required"
            >
              *
            </span>
            <input
              type="text"
              id={'id_helptext-' + question.key + '-name'}
              name={'helptext-' + question.key + '-name'}
              value={question.help_text}
              onChange={(e) => props.onHelpTextChange(e.target.value)}
              aria-invalid={errors.help_text ? 'true' : 'false'}
              aria-describedby={errors.help_text ? 'id_error-help-' + question.key : undefined}
            />
          </label>
          <FormFieldError
            id={'id_error-help-' + question.key}
            error={errors}
            field="help_text"
          />
        </div>
      )}
    </section>
  )
}
