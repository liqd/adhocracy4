import React from 'react'
import { render, screen } from '@testing-library/react'

import PollAnswerReview from '../PollDetail/PollAnswerReview'

describe('PollAnswerReview', () => {
  it('shows a submitted Likert no-answer option separately from the scale', () => {
    const question = {
      id: 3,
      label: 'I like this poll',
      help_text: '',
      is_open: false,
      is_likert: true,
      questionType: 'likert',
      multiple_choice: false,
      is_confidential: false,
      userChoices: [20],
      choices: [
        { id: 10, label: 'Strongly disagree', is_likert_no_answer: false },
        { id: 11, label: 'Disagree', is_likert_no_answer: false },
        { id: 12, label: 'Neither agree nor disagree', is_likert_no_answer: false },
        { id: 13, label: 'Agree', is_likert_no_answer: false },
        { id: 14, label: 'Strongly agree', is_likert_no_answer: false },
        { id: 20, label: 'No answer', is_other_choice: false, is_likert_no_answer: true }
      ]
    }

    render(<PollAnswerReview questions={[question]} />)

    expect(screen.getByLabelText('No answer')).toBeChecked()
    expect(screen.getByLabelText('Agree')).not.toBeChecked()
    expect(
      screen.getByText('This option is separate from the scale.')
    ).toBeInTheDocument()
  })
})
