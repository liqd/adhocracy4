import React, { useEffect, useRef, useState } from 'react'
import django from 'django'

import { TermsOfUseCheckbox } from '../../../static/TermsOfUseCheckbox'
import { PollQuestion } from './PollQuestion'

/**
 * Longform presentation: all questions on one page, a single submit at the
 * end and no progress bar. Shares the question markup with the funnel.
 */
const PollLongform = ({
  questions,
  answers,
  allowUnregisteredUsers,
  questionImagesEnabled,
  errors,
  useTermsOfUse,
  agreedTermsOfUse,
  orgTermsUrl,
  checkedTermsOfUse,
  showCaptcha,
  captcha,
  onSetCheckedTerms,
  onAnswerChange,
  onSubmit,
  isLoading,
  children
}) => {
  const isSubmitDisabled = (useTermsOfUse && !agreedTermsOfUse && !checkedTermsOfUse) ||
    (showCaptcha && !captcha)

  const [submitAttempt, setSubmitAttempt] = useState(0)
  const handledAttemptRef = useRef(0)
  const longformRef = useRef(null)

  useEffect(() => {
    if (isLoading || handledAttemptRef.current === submitAttempt) return
    const firstQuestion = questions.find((question) => {
      const questionErrors = errors?.[question.id]
      return Array.isArray(questionErrors) && questionErrors.length > 0
    })
    if (!firstQuestion) return

    const question = longformRef.current?.querySelector(
      `.poll-longform__question[data-question-id="${firstQuestion.id}"]`
    )
    if (!question) return

    handledAttemptRef.current = submitAttempt
    question.scrollIntoView?.({ behavior: 'smooth', block: 'center' })
    const focusTarget = question.querySelector(
      '[aria-invalid="true"], input, textarea, button'
    ) || question
    focusTarget.focus?.({ preventScroll: true })
  }, [errors, isLoading, questions, submitAttempt])

  const handleSubmit = () => {
    setSubmitAttempt((attempt) => attempt + 1)
    onSubmit()
  }

  return (
    <div className="poll-longform" ref={longformRef}>
      <div className="poll-longform__questions">
        {questions.map((question) => (
          <div
            className="poll-longform__question"
            key={question.id}
            data-question-id={question.id}
            tabIndex={-1}
          >
            <PollQuestion
              question={question}
              answer={answers[question.id]}
              allowUnregisteredUsers={allowUnregisteredUsers}
              questionImagesEnabled={questionImagesEnabled}
              errors={errors}
              disabled={isLoading}
              onAnswerChange={onAnswerChange}
            />
          </div>
        ))}
      </div>

      {useTermsOfUse && !agreedTermsOfUse && (
        <div className="col-12 mt-4">
          <TermsOfUseCheckbox
            id="terms-of-use"
            checked={checkedTermsOfUse}
            onChange={onSetCheckedTerms}
            orgTermsUrl={orgTermsUrl}
          />
        </div>
      )}

      {children}

      <div className="poll-longform__actions">
        <button
          type="button"
          className="btn poll__btn--dark"
          onClick={handleSubmit}
          disabled={isLoading || isSubmitDisabled}
        >
          {isLoading ? django.gettext('Submitting...') : django.gettext('Submit All')}
        </button>
      </div>
    </div>
  )
}

export default PollLongform
