import React from 'react'

import Comment from './comment'
import CommentLegacy from './comment_legacy'

const CommentList = (props) => {
  const compactLayout = props.compactLayout !== false
  const CommentComponent = compactLayout ? Comment : CommentLegacy
  return (
    <ul className="u-list-reset a4-comments">
      {
        props.comments.map((comment, index) => {
          // don't show ai report if there are no labels
          let aiReport = null
          if (comment.ai_report && comment.ai_report.label.length > 0) {
            aiReport = comment.ai_report
          }
          return (
            <CommentComponent
              comment_categories={comment.comment_categories}
              onRenderFinished={props.onRenderFinished}
              key={comment.id}
              user_name={comment.user_name}
              user_pk={comment.user_pk}
              user_profile_url={comment.user_profile_url}
              user_image={comment.user_image ? comment.user_image : comment.user_image_fallback}
              child_comments={comment.child_comments}
              created={comment.created}
              modified={comment.modified}
              authorIsModerator={comment.author_is_moderator}
              id={comment.id}
              content_type={comment.content_type}
              object_pk={comment.object_pk}
              is_deleted={comment.is_deleted}
              is_removed={comment.is_removed}
              is_censored={comment.is_censored}
              is_blocked={comment.is_blocked}
              is_moderator_marked={comment.is_moderator_marked}
              is_users_own_comment={comment.user_info.is_users_own_comment}
              authenticated_user_pk={comment.user_info.authenticated_user_pk}
              comment_content_type={comment.comment_content_type}
              has_viewing_permission={comment.user_info.has_viewing_permission}
              has_rating_permission={comment.user_info.has_rating_permission}
              has_changing_permission={comment.user_info.has_changing_permission}
              has_deleting_permission={comment.user_info.has_deleting_permission}
              has_moderating_permission={comment.user_info.has_moderating_permission}
              has_comment_commenting_permission={comment.user_info.has_comment_commenting_permission}
              index={index}
              parentIndex={props.parentIndex}
              onCommentDelete={props.onCommentDelete}
              onCommentSubmit={props.onCommentSubmit}
              onCommentModify={props.onCommentModify}
              positiveRatings={comment.ratings.positive_ratings}
              negativeRatings={comment.ratings.negative_ratings}
              userRating={comment.ratings.current_user_rating_value}
              userRatingId={comment.ratings.current_user_rating_id}
              replyError={comment.replyError}
              errorMessage={comment.errorMessage}
              onReplyErrorClick={props.onReplyErrorClick}
              editError={comment.editError}
              commentCategoryChoices={props.commentCategoryChoices}
              withCategories={props.withCategories}
              onEditErrorClick={props.onEditErrorClick}
              displayNotification={comment.displayNotification}
              anchoredCommentId={props.anchoredCommentId}
              anchoredCommentParentId={props.anchoredCommentParentId}
              hasCommentingPermission={props.hasCommentingPermission}
              wouldHaveCommentingPermission={props.wouldHaveCommentingPermission}
              projectIsPublic={props.projectIsPublic}
              moderatorFeedback={comment.moderator_feedback ? comment.moderator_feedback : null}
              aiReport={aiReport}
              useTermsOfUse={props.useTermsOfUse}
              agreedTermsOfUse={props.agreedTermsOfUse}
              orgTermsUrl={props.orgTermsUrl}
              setCommentError={props.setCommentError}
              setCommentEditError={props.setCommentEditError}
              hideNotification={props.hideNotification}
              userImage={props.userImage}
              showPlaceholder={props.showPlaceholder}
              compactLayout={compactLayout}
            >{comment.comment}
            </CommentComponent>
          )
        })
      }
    </ul>
  )
}

export default CommentList
