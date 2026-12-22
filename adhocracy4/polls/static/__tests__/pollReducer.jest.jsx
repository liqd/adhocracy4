import { pollReducer, initialState } from '../PollDetail/reducers/pollReducer'
import { ACTIONS, STATES } from '../PollDetail/utils/stateMachine'

const mandatoryChoice = {
  id: 1,
  label: 'Pick one',
  is_open: false,
  is_mandatory: true,
  multiple_choice: false,
  choices: [{ id: 10, label: 'A', is_other_choice: false }]
}

const mandatoryOpen = {
  id: 2,
  label: 'Say something',
  is_open: true,
  is_mandatory: true,
  multiple_choice: false,
  choices: []
}

const error = ['Please answer this question to continue.']

const answeringState = {
  ...initialState,
  state: STATES.ANSWERING,
  questions: [mandatoryChoice, mandatoryOpen],
  userAnswers: {},
  errors: { 1: error, 2: error }
}

describe('pollReducer mandatory question errors', () => {
  it('clears only the error of the question that was answered', () => {
    const state = pollReducer(answeringState, {
      type: ACTIONS.UPDATE_ANSWER,
      payload: {
        questionId: 1,
        answerData: { choices: [10], open_answer: '', other_choice_answer: '' }
      }
    })

    expect(state.errors).toEqual({ 2: error })
  })

  it('keeps the error while the answer is still invalid', () => {
    const state = pollReducer(answeringState, {
      type: ACTIONS.UPDATE_ANSWER,
      payload: {
        questionId: 2,
        answerData: { choices: [], open_answer: '   ', other_choice_answer: '' }
      }
    })

    expect(state.errors).toEqual({ 1: error, 2: error })
  })
})
