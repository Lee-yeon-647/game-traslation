"""Qt 논리 좌표와 캡처용 물리 좌표 변환. Windows의 Qt 화면 원점은 물리 좌표와 같다."""

from .capture import Region


def to_physical(screen_origin, scale, local_rect):
    local_x, local_y, width, height = local_rect
    return Region(
        screen_origin[0] + round(local_x * scale),
        screen_origin[1] + round(local_y * scale),
        round(width * scale),
        round(height * scale),
    )


def to_logical(screen_origin, scale, region):
    return (
        screen_origin[0] + round((region.left - screen_origin[0]) / scale),
        screen_origin[1] + round((region.top - screen_origin[1]) / scale),
        round(region.width / scale),
        round(region.height / scale),
    )


def place_subtitle(region_rect, screen_rect, subtitle_height, gap=8):
    """영역 아래, 안 되면 위, 둘 다 안 되면 화면 맨 아래. 반환값의 마지막은 영역과 겹치는지 여부."""
    region_x, region_y, region_width, region_height = region_rect
    screen_x, screen_y, screen_width, screen_height = screen_rect
    width = min(max(region_width, 480), screen_width)
    x = min(max(region_x + (region_width - width) // 2, screen_x), screen_x + screen_width - width)
    below = region_y + region_height + gap
    above = region_y - gap - subtitle_height
    if below + subtitle_height <= screen_y + screen_height:
        return x, below, width, False
    if above >= screen_y:
        return x, above, width, False
    y = screen_y + screen_height - subtitle_height
    return x, y, width, y < region_y + region_height and y + subtitle_height > region_y
