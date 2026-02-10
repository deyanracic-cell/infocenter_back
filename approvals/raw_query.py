

FOR_APPROVAL_COUNTS = """
WITH approvals AS (
    SELECT
        COALESCE("articles_article"."status", "info_messages_infomessage"."status") AS "common_status"
    FROM "approvals_approval"
             LEFT OUTER JOIN "info_messages_infomessage"
                             ON ("approvals_approval"."info_message_id" = "info_messages_infomessage"."id")
             LEFT OUTER JOIN "articles_article"
                             ON ("approvals_approval"."article_id" = "articles_article"."id")
    WHERE ((NOT "info_messages_infomessage"."is_delete" OR NOT "articles_article"."is_delete")
        AND "approvals_approval"."need_approval"
        AND NOT (COALESCE("articles_article"."status", "info_messages_infomessage"."status") =
                 'published')
        AND (%(user_id)s is null or user_id = %(user_id)s))
    GROUP BY "approvals_approval"."info_message_id",
             "approvals_approval"."article_id",
             COALESCE("articles_article"."status", "info_messages_infomessage"."status"))
SELECT common_status,
       COUNT(common_status) status_count
FROM approvals
GROUP BY common_status
"""
