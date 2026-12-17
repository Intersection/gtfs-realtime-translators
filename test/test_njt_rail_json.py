import pytest
from google.transit import gtfs_realtime_pb2 as gtfs_realtime

from gtfs_realtime_translators.factories import FeedMessage
from gtfs_realtime_translators.translators import NjtRailJsonGtfsRealtimeTranslator
from gtfs_realtime_translators.bindings import intersection_pb2 as intersection_gtfs_realtime


@pytest.fixture
def njt_rail_json():
    with open('test/fixtures/njt_rail_json.json') as f:
        raw = f.read()
    return raw


@pytest.fixture
def message(njt_rail_json):
    translator = NjtRailJsonGtfsRealtimeTranslator(stop_id='NP')
    return translator(njt_rail_json)


def get_custom_status(entity):
    return entity.trip_update.Extensions[intersection_gtfs_realtime.intersection_trip_update].custom_status


def test_njt_rail_json_data(message):
    entity = message.entity[0]
    trip_update = entity.trip_update
    stop_time_update = trip_update.stop_time_update[0]

    assert message.header.gtfs_realtime_version == FeedMessage.VERSION
    assert len(message.entity) == 4
    assert entity.id == '1'

    assert trip_update.trip.route_id == '10'
    assert stop_time_update.stop_id == 'NP'
    # 16-Dec-2026 12:19:30 PM America/New_York, SEC_LATE 0
    assert stop_time_update.departure.time == 1797441570
    assert stop_time_update.arrival.time == 1797441570

    intersection_trip_update = trip_update.Extensions[intersection_gtfs_realtime.intersection_trip_update]
    assert intersection_trip_update.headsign == 'Trenton &#9992'
    assert intersection_trip_update.block_id == '3841'
    assert intersection_trip_update.custom_status == 'in 14 Min'
    assert intersection_trip_update.route_icon == 'airport'

    intersection_stop_time_update = stop_time_update.Extensions[intersection_gtfs_realtime.intersection_stop_time_update]
    assert intersection_stop_time_update.track == '4'
    assert intersection_stop_time_update.stop_name == 'Newark Penn'


def test_running_train_is_not_canceled(message):
    trip_update = message.entity[0].trip_update

    assert not trip_update.trip.HasField('schedule_relationship')
    assert get_custom_status(message.entity[0]) == 'in 14 Min'


def test_stop_status_cancelled_without_train_status_is_not_canceled(message):
    entity = message.entity[1]

    assert not entity.trip_update.trip.HasField('schedule_relationship')
    assert entity.trip_update.Extensions[intersection_gtfs_realtime.intersection_trip_update].block_id == '3840'


def test_train_canceled_by_train_status(message):
    entity = message.entity[2]

    assert entity.trip_update.trip.schedule_relationship == gtfs_realtime.TripDescriptor.CANCELED
    assert get_custom_status(entity) == 'CANCELLED'
    assert entity.trip_update.Extensions[intersection_gtfs_realtime.intersection_trip_update].block_id == '5132'


def test_train_canceled_only_after_station_is_not_canceled(message):
    entity = message.entity[3]

    assert not entity.trip_update.trip.HasField('schedule_relationship')
    assert entity.trip_update.Extensions[intersection_gtfs_realtime.intersection_trip_update].block_id == '5125'


@pytest.mark.parametrize('train_status', ['Cancelled', 'CANCELLED', 'cancelled', 'Canceled', 'CANCELED',
                                          'canceled', 'Cancel', ' CANCELLED ', 'Train Cancelled'])
def test_is_canceled_is_case_and_spelling_insensitive(train_status):
    item = {'STATUS': train_status}

    assert NjtRailJsonGtfsRealtimeTranslator.is_canceled(item)


@pytest.mark.parametrize('train_status', [None, '', ' ', 'in 14 Min', 'All Aboard', 'BOARDING'])
def test_is_canceled_is_false_for_other_statuses(train_status):
    item = {'STATUS': train_status}

    assert not NjtRailJsonGtfsRealtimeTranslator.is_canceled(item)


def test_is_canceled_handles_missing_status():
    assert not NjtRailJsonGtfsRealtimeTranslator.is_canceled({})
