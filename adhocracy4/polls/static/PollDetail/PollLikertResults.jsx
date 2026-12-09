import React from 'react'
import django from 'django'

import QuestionImage from './QuestionImage'

const translated = {
  agreement: django.gettext('Agreement'),
  neutral: django.gettext('Neutral'),
  disagreement: django.gettext('Disagreement'),
  noAnswer: django.gettext('No answer'),
  showDetails: django.gettext('Show details'),
  scalePoint: django.gettext('Scale point'),
  count: django.gettext('Count'),
  share: django.gettext('Share'),
  answered: django.gettext('Answered'),
  selected: django.gettext('Selected'),
  barLabel: django.gettext('Distribution of answers on the Likert scale')
}

const percent = (count, total) => (total ? (count / total) * 100 : 0)

const formatPercent = (value) => new Intl.NumberFormat(undefined, {
  minimumFractionDigits: 1,
  maximumFractionDigits: 1
}).format(value) + ' %'

const LikertResultBar = ({ segments, center }) => (
  <div
    className="poll-likert-result__bar"
    role="img"
    aria-label={translated.barLabel}
  >
    {center !== null && (
      <span
        className="poll-likert-result__center"
        style={{ left: center + '%' }}
        aria-hidden="true"
      />
    )}
    {segments.map((segment) => (
      <span
        key={segment.key}
        className={'poll-likert-result__segment ' + segment.className}
        style={{ width: segment.share + '%' }}
        title={segment.label + ': ' + formatPercent(segment.share)}
      >
        <span className="poll-likert-result__segment-label">
          {formatPercent(segment.share)}
        </span>
      </span>
    ))}
  </div>
)

export const PollLikertResults = ({ question, userChoices = [] }) => {
  const choices = question.choices || []
  const scaleChoices = choices.filter((choice) => !choice.is_likert_no_answer)
  const noAnswerChoice = choices.find((choice) => choice.is_likert_no_answer)
  const userChoiceId = userChoices.length ? userChoices[0] : null

  const isUserChoice = (id) => userChoiceId != null && id === userChoiceId

  const counts = scaleChoices.map((choice) => choice.count ?? 0)
  const scaleTotal = counts.reduce((sum, count) => sum + count, 0)
  const noAnswerCount = noAnswerChoice ? (noAnswerChoice.count ?? 0) : 0
  const answeredTotal = scaleTotal + noAnswerCount

  const neutralIndex = Math.floor(scaleChoices.length / 2)
  const negativeChoices = scaleChoices.slice(0, neutralIndex)
  const neutralChoice = scaleChoices[neutralIndex]
  const positiveChoices = scaleChoices.slice(neutralIndex + 1)

  const sumCounts = (items) => items.reduce(
    (sum, choice) => sum + (choice.count ?? 0),
    0
  )

  const negativeCount = sumCounts(negativeChoices)
  const neutralCount = neutralChoice ? (neutralChoice.count ?? 0) : 0
  const positiveCount = sumCounts(positiveChoices)

  const segments = [
    ...negativeChoices.map((choice, index) => ({
      key: choice.id,
      label: choice.label,
      share: percent(choice.count ?? 0, scaleTotal),
      className: 'poll-likert-result__segment--negative poll-likert-result__segment--tone-' + (index + 1)
    })),
    ...(neutralChoice
      ? [{
          key: neutralChoice.id,
          label: neutralChoice.label,
          share: percent(neutralChoice.count ?? 0, scaleTotal),
          className: 'poll-likert-result__segment--neutral'
        }]
      : []),
    ...positiveChoices.map((choice, index) => ({
      key: choice.id,
      label: choice.label,
      share: percent(choice.count ?? 0, scaleTotal),
      className: 'poll-likert-result__segment--positive poll-likert-result__segment--tone-' + (index + 1)
    }))
  ]

  const negativeShare = percent(negativeCount, scaleTotal)
  const neutralShare = percent(neutralCount, scaleTotal)
  const positiveShare = percent(positiveCount, scaleTotal)
  const center = segments.length
    ? percent(negativeCount + neutralCount / 2, scaleTotal)
    : null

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

      <div className="poll-likert-result__summary">
        <div className="poll-likert-result__figure poll-likert-result__figure--negative">
          <span className="poll-likert-result__figure-label">
            {translated.disagreement}
          </span>
          <span className="poll-likert-result__figure-value">
            {formatPercent(negativeShare)}
          </span>
        </div>
        <div className="poll-likert-result__figure poll-likert-result__figure--neutral">
          <span className="poll-likert-result__figure-label">
            {translated.neutral}
          </span>
          <span className="poll-likert-result__figure-value">
            {formatPercent(neutralShare)}
          </span>
        </div>
        <div className="poll-likert-result__figure poll-likert-result__figure--positive">
          <span className="poll-likert-result__figure-label">
            {translated.agreement}
          </span>
          <span className="poll-likert-result__figure-value">
            {formatPercent(positiveShare)}
          </span>
        </div>
      </div>

      <LikertResultBar segments={segments} center={center} />

      <ul className="poll-likert-result__legend">
        {segments.map((segment) => (
          <li
            key={segment.key}
            className={
              'poll-likert-result__legend-item' +
              (isUserChoice(segment.key)
                ? ' poll-likert-result__legend-item--selected'
                : '')
            }
          >
            <span
              className={'poll-likert-result__legend-swatch ' + segment.className}
              aria-hidden="true"
            />
            <span className="poll-likert-result__legend-label">
              {segment.label}
              {isUserChoice(segment.key) && (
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
              {formatPercent(segment.share)}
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
              <th scope="col">{translated.share}</th>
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
                <td>{formatPercent(percent(choice.count ?? 0, scaleTotal))}</td>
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
            {' '}
            ({formatPercent(percent(noAnswerCount, answeredTotal))})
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
