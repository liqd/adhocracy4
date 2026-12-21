import React from 'react'
import django from 'django'

import QuestionImage from './QuestionImage'

const translated = {
  noAnswer: django.gettext('No answer'),
  showDetails: django.gettext('Show details'),
  scalePoint: django.gettext('Scale point'),
  count: django.gettext('Count'),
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

  const neutralIndex = Math.floor(scaleChoices.length / 2)

  const getSwatchClass = (index) => {
    if (index < neutralIndex) {
      const tone = index === neutralIndex - 1 ? ' poll-likert-result__legend-swatch--tone-2' : ''
      return 'poll-likert-result__legend-swatch--negative' + tone
    }
    if (index === neutralIndex) {
      return 'poll-likert-result__legend-swatch--neutral'
    }
    const tone = index > neutralIndex + 1 ? ' poll-likert-result__legend-swatch--tone-2' : ''
    return 'poll-likert-result__legend-swatch--positive' + tone
  }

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

      <ul className="poll-likert-result__legend">
        {scaleChoices.map((choice, index) => (
          <li
            key={choice.id}
            className={
              'poll-likert-result__legend-item' +
              (isUserChoice(choice.id)
                ? ' poll-likert-result__legend-item--selected'
                : '')
            }
          >
            <span
              className={'poll-likert-result__legend-swatch ' + getSwatchClass(index)}
              aria-hidden="true"
            />
            <span className="poll-likert-result__legend-label">
              {choice.label}
              {isUserChoice(choice.id) && (
                <>
                  {' '}
                  <i
                    className="fas fa-check poll-likert-result__selected-icon"
                    aria-hidden="true"
                  />
                  <span className="visually-hidden">{translated.selected}</span>
                </>
              )}
            </span>
            <span className="poll-likert-result__legend-value">
              {choice.count ?? 0}
            </span>
          </li>
        ))}
      </ul>

      <details className="poll-likert-result__details">
        <summary>{translated.showDetails}</summary>
        <table className="poll-likert-result__table">
          <caption className="visually-hidden">
            {question.label}
          </caption>
          <thead>
            <tr>
              <th scope="col">{translated.scalePoint}</th>
              <th scope="col">{translated.count}</th>
            </tr>
          </thead>
          <tbody>
            {scaleChoices.map((choice) => (
              <tr
                key={choice.id}
                className={
                  isUserChoice(choice.id)
                    ? 'poll-likert-result__row--selected'
                    : undefined
                }
              >
                <th scope="row">
                  {choice.label}
                  {isUserChoice(choice.id) && (
                    <>
                      {' '}
                      <i
                        className="fas fa-check poll-likert-result__selected-icon"
                        aria-hidden="true"
                      />
                      <span className="visually-hidden">{translated.selected}</span>
                    </>
                  )}
                </th>
                <td>{choice.count ?? 0}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>

      {noAnswerChoice && (
        <div
          className={
            'poll-likert-result__no-answer' +
            (isUserChoice(noAnswerChoice.id)
              ? ' poll-likert-result__no-answer--selected'
              : '')
          }
        >
          <span className="poll-likert-result__figure-label">
            {translated.noAnswer}
            {isUserChoice(noAnswerChoice.id) && (
              <>
                {' '}
                <i
                  className="fas fa-check poll-likert-result__selected-icon"
                  aria-hidden="true"
                />
                <span className="visually-hidden">{translated.selected}</span>
              </>
            )}
          </span>
          <span className="poll-likert-result__figure-value">
            {noAnswerCount}
          </span>
        </div>
      )}

      <div className="a4-muted">
        {django.interpolate(participantText, [answeredTotal])}
      </div>
    </div>
  )
}

export default PollLikertResults
