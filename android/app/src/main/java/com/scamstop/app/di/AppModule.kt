package com.scamstop.app.di

import android.content.Context
import androidx.room.Room
import com.scamstop.app.data.AppPreferencesRepository
import com.scamstop.app.data.CheckRepository
import com.scamstop.app.data.LocalCheckRepository
import com.scamstop.app.data.RoomAppPreferencesRepository
import com.scamstop.app.data.local.AppDatabase
import com.scamstop.app.data.local.AppStateDao
import com.scamstop.app.data.local.CheckHistoryDao
import dagger.Binds
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.android.qualifiers.ApplicationContext
import dagger.hilt.components.SingletonComponent
import javax.inject.Singleton
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers

@Module
@InstallIn(SingletonComponent::class)
abstract class BindingsModule {
    @Binds
    abstract fun bindPreferences(impl: RoomAppPreferencesRepository): AppPreferencesRepository

    @Binds
    abstract fun bindCheckRepository(impl: LocalCheckRepository): CheckRepository
}

@Module
@InstallIn(SingletonComponent::class)
object AppModule {
    @Provides
    @Singleton
    fun provideDatabase(@ApplicationContext context: Context): AppDatabase =
        Room.databaseBuilder(context, AppDatabase::class.java, "scamstop.db")
            .fallbackToDestructiveMigration()
            .build()

    @Provides
    fun provideCheckHistoryDao(db: AppDatabase): CheckHistoryDao = db.checkHistoryDao()

    @Provides
    fun provideAppStateDao(db: AppDatabase): AppStateDao = db.appStateDao()

    @Provides
    fun provideDefaultDispatcher(): CoroutineDispatcher = Dispatchers.Default
}
