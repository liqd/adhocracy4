import React from 'react'

import FormFieldError from '../../../static/FormFieldError'
import { LikertScale } from './LikertScale'
import { PollQuestionLayout } from './PollQuestionLayout'

export const PollLikert = ({
  question,
  allowUnregisteredUsers,
  onAnswerChange,
  errors,
  questionImagesEnabled
}) => {
  const userChoices = question.userChoices || []
  const selectedChoiceId = userChoices.length ? userChoices[0] : null
  const canVote = (question.authenticated || allowUnregisteredUsers) && !question.isReadOnly
  const errorRecord = errors || {}
  const errorId = errorRecord[question.id] ? 'id_error-' + question.id : undefined

  const handleSelect = (choiceId) => {
    onAnswerChange(question.id, choiceId, 'single')
  }

  return (
    <PollQuestionLayout
      question={question}
      questionImagesEnabled={questionImagesEnabled}
    >
      <LikertScale
        choices={question.choices}
        selectedChoiceId={selectedChoiceId}
        onSelect={handleSelect}
        disabled={!canVote}
        name={'question-' + question.id}
        required={!!question.is_mandatory}
        errorId={errorId}
        showHelpText
      />
      <FormFieldError
        id={errorId}
        error={errors}
        field={question.id}
        role="alert"
      />
    </PollQuestionLayout>
  )
}

export default PollLikert
