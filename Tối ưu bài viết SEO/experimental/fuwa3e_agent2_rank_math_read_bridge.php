<?php
/**
 * Plugin Name: FUWA3E Agent 2 Rank Math Read-Only Bridge
 * Description: Authenticated GET-only access to Rank Math Focus Keyword for existing Posts.
 * Version: 0.1.0
 *
 * This bridge never writes WordPress or Rank Math metadata. It is intentionally
 * separate from Agent 1's draft-only bridge.
 */

if ( ! defined( 'ABSPATH' ) ) {
    exit;
}

const FUWA3E_AGENT2_RANK_MATH_FOCUS_KEY = 'rank_math_focus_keyword';

function fuwa3e_agent2_read_allowed_post( $post_id ) {
    $post = get_post( $post_id );

    return $post
        && 'post' === $post->post_type
        && current_user_can( 'edit_post', $post_id );
}

function fuwa3e_agent2_rank_math_read( WP_REST_Request $request ) {
    $post_id = absint( $request['id'] );
    if ( ! fuwa3e_agent2_read_allowed_post( $post_id ) ) {
        return new WP_Error(
            'forbidden_post',
            'Authenticated user cannot read this Post.',
            array( 'status' => 403 )
        );
    }

    $exists = metadata_exists( 'post', $post_id, FUWA3E_AGENT2_RANK_MATH_FOCUS_KEY );
    $value  = get_post_meta( $post_id, FUWA3E_AGENT2_RANK_MATH_FOCUS_KEY, true );
    $set    = $exists && is_string( $value ) && '' !== trim( $value );
    $post   = get_post( $post_id );

    return rest_ensure_response(
        array(
            'post_id'   => $post_id,
            'post_type' => 'post',
            'status'    => get_post_status( $post_id ),
            'slug'      => $post ? $post->post_name : '',
            'link'      => get_permalink( $post_id ),
            'meta'      => array(
                FUWA3E_AGENT2_RANK_MATH_FOCUS_KEY => array(
                    'state' => $set ? 'set' : 'not_set',
                    'value' => $set ? $value : null,
                ),
            ),
        )
    );
}

add_action(
    'rest_api_init',
    function () {
        register_rest_route(
            'fuwa3e-agent2/v1',
            '/seo-meta/(?P<id>\d+)',
            array(
                'methods'             => WP_REST_Server::READABLE,
                'callback'            => 'fuwa3e_agent2_rank_math_read',
                'permission_callback' => function ( WP_REST_Request $request ) {
                    return fuwa3e_agent2_read_allowed_post( absint( $request['id'] ) );
                },
            )
        );
    }
);
