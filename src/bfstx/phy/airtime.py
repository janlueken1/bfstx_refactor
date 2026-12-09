"""Packet airtime / preamble duration per PHY (verbatim port of air_time_computation.py)."""
import pandas as pd
import numpy as np

### IEEE802.15.04 NARROWBAND ###
IEEE802154_PREAMBLE = 5 
IEEE802154_DATARATE = 250 * 10**3
IEEE802154_CRC = 2
BYTES_TO_BITS_CONVERSION = 8

### BLE ###

BLE_ACCESS_ADDRESS = 4
BLE_CRC = 3
CI = 2
TERM_1 = 3
TERM_2 = 3/8
HEADER = 2
MIC = 4

BLE_SYMBOL_RATE = 1 * 10**6

BLE_2M_PREAMBLE_LENGTH = 2
BLE_2M_SYMBOL_RATE = 2 * 10**6

BLE_1M_PREAMBLE_LENGTH = 1

BLE_500K_PREAMBLE_LENGTH = 10
BLE_500K_FEC_FACTOR = 2

BLE_125K_PREAMBLE_LENGTH = 10
BLE_125K_FEC_FACTOR = 8

class IEEE802154:
    preamble_length = IEEE802154_PREAMBLE
    datarate = IEEE802154_DATARATE
    crc_length = IEEE802154_CRC
    def __init__(self, payload_length, type):
        self.payload_length = payload_length
        self.type = type

    def compute_on_air_duration(self):
        air_time_seconds = ((self.preamble_length + self.payload_length + self.crc_length) * BYTES_TO_BITS_CONVERSION )/ self.datarate
        return air_time_seconds

    def get_t_preamble(self):
        return (self.preamble_length * BYTES_TO_BITS_CONVERSION )/self.datarate


class BLE:
    access_address_length = BLE_ACCESS_ADDRESS
    crc_length = BLE_CRC
    header = HEADER
    mic = MIC

    def __init__(self, preamble_length, payload_length, symbol_rate, type):
        self.preamble_length = preamble_length 
        self.payload_length = payload_length
        self.symbol_rate = symbol_rate
        self.type = type

    def get_t_preamble(self):
        return (self.preamble_length * BYTES_TO_BITS_CONVERSION )/self.symbol_rate

class UncodedBLE(BLE):
    def compute_on_air_duration(self):
        air_time_seconds = ((self.preamble_length + self.access_address_length + self.payload_length + self.crc_length) * BYTES_TO_BITS_CONVERSION )/ self.symbol_rate
        return air_time_seconds
    

class CodedBLE(BLE):
    ci = CI
    term_1 = TERM_1
    term_2 = TERM_2
    def __init__(self, preamble_length, payload_length, symbol_rate, type, fec_factor):
        super().__init__(preamble_length, payload_length, symbol_rate, type)
        self.fec_factor = fec_factor
    
    

    def compute_on_air_duration(self):
        ''' Current understanding: 
            * symble rate is always 1M
            * preamble, ci and term_1 -> no coding
            * access address -> always coded with FEC 1:8
            * header, MIC, payload, CRC and term_2 -> coded with actual FEC
        '''
        air_time_seconds =((self.preamble_length + self.ci + self.term_1 + self.access_address_length * 8 + (self.header+ self.mic + self.payload_length + self.crc_length + self.term_2) * self.fec_factor) * BYTES_TO_BITS_CONVERSION) / self.symbol_rate
        return air_time_seconds


def get_airtime(payload_length, mode):
    match mode:
        case "BLE125K":
            return CodedBLE(BLE_125K_PREAMBLE_LENGTH, payload_length, BLE_SYMBOL_RATE, mode, 8).compute_on_air_duration()
        case "BLE500K":
            return CodedBLE(BLE_500K_PREAMBLE_LENGTH, payload_length, BLE_SYMBOL_RATE, mode, 2).compute_on_air_duration()
        case "BLE1M":
            return UncodedBLE(BLE_1M_PREAMBLE_LENGTH, payload_length, BLE_SYMBOL_RATE, mode).compute_on_air_duration()
        case "BLE2M":
            return UncodedBLE(BLE_2M_PREAMBLE_LENGTH, payload_length, BLE_2M_SYMBOL_RATE, mode).compute_on_air_duration()
        case "NARROWBAND":
            return IEEE802154(payload_length, mode).compute_on_air_duration()
        case _:
            return None


def get_preamble_duration(mode):
    match mode:
        case "BLE125K":
            return CodedBLE(BLE_125K_PREAMBLE_LENGTH, 0, BLE_SYMBOL_RATE, mode, 8).get_t_preamble()
        case "BLE500K":
            return CodedBLE(BLE_500K_PREAMBLE_LENGTH, 0, BLE_SYMBOL_RATE, mode, 2).get_t_preamble()
        case "BLE1M":
            return UncodedBLE(BLE_1M_PREAMBLE_LENGTH, 0, BLE_SYMBOL_RATE, mode).get_t_preamble()
        case "BLE2M":
            return UncodedBLE(BLE_2M_PREAMBLE_LENGTH, 0, BLE_2M_SYMBOL_RATE, mode).get_t_preamble()
        case "NARROWBAND":
            return IEEE802154(0, mode).get_t_preamble()
        case _:
            return None





