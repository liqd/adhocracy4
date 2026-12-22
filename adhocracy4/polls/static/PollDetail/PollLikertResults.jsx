import React from 'react'
import django from 'django'

import QuestionImage from './QuestionImage'

const translated = {
  selected: django.gettext('Selected')
}

export const PollLikertResults = ({ question, userChoices = [] }) => {
  const choices = question.choices || []
  const scaleChoices = choices.filter((choice) => !choice.is_likert_no_answer)
  const noAnswerChoice = choices.find((choice) => choice.is_likert_no_answer)
  const userChoiceId = userChoices.length ? userChoices[0] : null

  const isUserChoice = (id) => userChoiceId != null && id === userChoiceId

  const scaleTotal = scaleChoices.reduce(
    (sum, choice) => sum + (choice.count ?? 0),
    0
  )
  const noAnswerCount = noAnswerChoice ? (noAnswerChoice.count ?? 0) : 0
  const answeredTotal = scaleTotal + noAnswerCount

  const getShare = (choice) => (
    scaleTotal
      ? Math.round(((choice.count ?? 0) / scaleTotal) * 100)
      : 0
  )

  const participantText = django.ngettext(
    '1 person has answered.',
    '%s people have answered.',
    answeredTotal
  )

  return (
    <div className="poll poll--result poll--likert-result">
      <h2>{question.label}</h2>
      {question.image_url && (
        <QuestionImage
          imageUrl={question.image_url}
          alt={question.image_alt_text || question.label}
        />
      )}
      {question.help_text && (
        <div className="poll__help-text">{question.help_text}</div>
      )}

      <ul className="poll-likert-result__list">
        {scaleChoices.map((choice, index) => {
          const selected = isUserChoice(choice.id)
          const share = getShare(choice)
          return (
            <li
              key={choice.id}
              className={
                'poll-likert-result__item' +
                (selected ? ' poll-likert-result__item--selected' : '')
              }
            >
              <span
                className="poll-likert-result__fill"
                style={{ width: share + '%' }}
                aria-hidden="true"
              />
              <span className="poll-likert-result__content">
                <span
                  className="poll-likert-result__indicator"
                  aria-hidden="true"
                >
                  {selected && <i className="fas fa-check" aria-hidden="true" />}
                </span>
                <span className="poll-likert-result__number" aria-hidden="true">
                  {index + 1}
                </span>
                <span className="poll-likert-result__label">
                  {choice.label}
                  {selected && (
                    <>
                      {' '}
                      <span className="visually-hidden">
                        {translated.selected}
                      </span>
                    </>
                  )}
                </span>
                <span className="poll-likert-result__value">
                  {share}%
                </span>
              </span>
            </li>
          )
        })}
      </ul>

      <div className="a4-muted">
        {django.interpolate(participantText, [answeredTotal])}
      </div>
    </div>
  )
}

export default PollLikertResults
